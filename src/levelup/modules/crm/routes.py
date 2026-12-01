from flask import Blueprint, Response, abort, current_app, flash, g, redirect, render_template, request, url_for

from ...core.access.policy import Action, Module
from ...core.route_helpers import can_module, require_module
from ...domain.validation import InputError
from .services import CRMService

bp = Blueprint('crm', __name__, url_prefix='/crm', template_folder='templates')


def _svc() -> CRMService:
    return current_app.extensions['services']['crm']


@bp.get('/')
@require_module(Module.CRM, Action.READ)
def index():
    svc = _svc()
    q = request.args.get('q', '')
    tag = request.args.get('tag', '')
    companies = svc.search_companies(g.tenant, q, tag)
    contacts = svc.list_contacts(g.tenant, query=q, tag=tag)
    custom_fields = svc.repo.list_entities(g.tenant, 'custom_fields')
    custom_values = svc.repo.list_entities(g.tenant, 'custom_values')
    smart_lists = svc.repo.list_entities(g.tenant, 'smart_lists')
    timeline = sorted(svc.repo.list_entities(g.tenant, 'timeline'), key=lambda x: x.get('at', ''), reverse=True)[:30]
    return render_template(
        'crm/index.html',
        companies=companies,
        contacts=contacts,
        custom_fields=custom_fields,
        custom_values=custom_values,
        smart_lists=smart_lists,
        timeline=timeline,
        query=q,
        tag=tag,
        editable=can_module(Module.CRM, Action.WRITE),
    )


@bp.post('/empresas')
@require_module(Module.CRM, Action.WRITE)
def create_company():
    try:
        item = _svc().create_company(
            g.tenant, g.uid, g.user_email,
            request.form.get('name', ''), request.form.get('sector', ''),
            request.form.get('cnpj', ''), request.form.get('website', ''),
            request.form.get('owner', ''), request.form.get('tags', ''),
        )
        flash(f'Empresa cadastrada: {item["name"]}.', 'success')
    except InputError as exc:
        flash(str(exc), 'error')
    return redirect(url_for('.index'), code=303)


@bp.post('/contatos')
@require_module(Module.CRM, Action.WRITE)
def create_contact():
    try:
        item = _svc().create_contact(
            g.tenant, g.uid, g.user_email,
            request.form.get('company_id', ''), request.form.get('name', ''),
            request.form.get('email', ''), request.form.get('phone', ''),
            request.form.get('role_title', ''), request.form.get('owner', ''),
            request.form.get('tags', ''), request.form.get('opt_in_whatsapp') == '1',
            request.form.get('consent_evidence', ''),
        )
        flash(f'Contato vinculado: {item["name"]}.', 'success')
    except (InputError, LookupError) as exc:
        flash(str(exc), 'error')
    return redirect(url_for('.index'), code=303)


@bp.post('/contatos/consentimento')
@require_module(Module.CRM, Action.WRITE)
def consent():
    try:
        _svc().update_consent(
            g.tenant, g.uid, g.user_email,
            request.form.get('contact_id', ''), request.form.get('channel', 'whatsapp'),
            request.form.get('opt_in') == '1', request.form.get('dnd') == '1',
            request.form.get('evidence', ''),
        )
        flash('Preferência LGPD atualizada.', 'success')
    except (InputError, LookupError) as exc:
        flash(str(exc), 'error')
    return redirect(url_for('.index'), code=303)


@bp.post('/contatos/mesclar')
@require_module(Module.CRM, Action.WRITE)
def merge():
    try:
        merged = _svc().merge_contacts(g.tenant, g.uid, g.user_email, request.form.get('source_id', ''), request.form.get('target_id', ''))
        flash(f'Contatos mesclados em {merged["name"]}.', 'success')
    except (InputError, LookupError) as exc:
        flash(str(exc), 'error')
    return redirect(url_for('.index'), code=303)


@bp.post('/campos')
@require_module(Module.CRM, Action.WRITE)
def custom_field():
    try:
        _svc().define_custom_field(g.tenant, g.uid, g.user_email, request.form.get('key', ''), request.form.get('label', ''), request.form.get('field_type', 'text'), request.form.get('options', ''))
        flash('Campo personalizado salvo.', 'success')
    except InputError as exc:
        flash(str(exc), 'error')
    return redirect(url_for('.index'), code=303)


@bp.post('/valores')
@require_module(Module.CRM, Action.WRITE)
def custom_value():
    try:
        _svc().set_custom_value(g.tenant, g.uid, g.user_email, request.form.get('key', ''), request.form.get('value', ''))
        flash('Valor personalizado salvo.', 'success')
    except InputError as exc:
        flash(str(exc), 'error')
    return redirect(url_for('.index'), code=303)


@bp.post('/listas')
@require_module(Module.CRM, Action.WRITE)
def smart_list():
    try:
        _svc().save_smart_list(g.tenant, g.uid, g.user_email, request.form.get('name', ''), request.form.get('tag_filter', ''), request.form.get('query_filter', ''))
        flash('Lista inteligente salva.', 'success')
    except InputError as exc:
        flash(str(exc), 'error')
    return redirect(url_for('.index'), code=303)


@bp.post('/timeline')
@require_module(Module.CRM, Action.WRITE)
def add_timeline():
    try:
        _svc().add_timeline(g.tenant, g.uid, g.user_email, request.form.get('company_id', ''), request.form.get('contact_id', ''), request.form.get('kind', 'nota'), request.form.get('summary', ''), request.form.get('attachment_name', ''))
        flash('Registro adicionado à linha do tempo.', 'success')
    except InputError as exc:
        flash(str(exc), 'error')
    return redirect(url_for('.index'), code=303)


@bp.post('/importar')
@require_module(Module.CRM, Action.WRITE)
def import_csv():
    try:
        res = _svc().import_csv(g.tenant, g.uid, g.user_email, request.form.get('company_id', ''), request.form.get('csv_text', ''))
        flash(f'Importação concluída: {res["created"]} criados, {res["skipped"]} ignorados.', 'success')
    except (InputError, LookupError) as exc:
        flash(str(exc), 'error')
    return redirect(url_for('.index'), code=303)


@bp.get('/exportar.csv')
@require_module(Module.CRM, Action.READ)
def export_csv():
    data = _svc().export_contacts_csv(g.tenant)
    return Response(data, mimetype='text/csv', headers={'Content-Disposition': 'attachment; filename="contatos-levelup.csv"'})
