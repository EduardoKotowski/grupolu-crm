from flask import Blueprint, current_app, flash, g, redirect, render_template, request, url_for

from ...core.access.policy import Action, Module
from ...core.route_helpers import can_module, require_module
from ...domain.models import Money
from ...domain.validation import InputError
from .services import SalesService

bp = Blueprint('sales', __name__, url_prefix='/vendas', template_folder='templates')


def _svc() -> SalesService:
    return current_app.extensions['services']['sales']


@bp.get('/')
@require_module(Module.SALES, Action.READ)
def index():
    svc = _svc()
    crm_svc = current_app.extensions['services']['crm']
    pipelines = svc.repo.list_pipelines(g.tenant)
    active_pl = svc.ensure_default_pipeline(g.tenant) if not pipelines else next((p for p in pipelines if p['id'] == request.args.get('pipeline_id')), pipelines[0])
    pipelines = svc.repo.list_pipelines(g.tenant)
    view_mode = 'list' if request.args.get('view') == 'list' else 'kanban'
    deals = [d for d in svc.repo.list_deals(g.tenant) if d.get('pipeline_id') == active_pl['id']]
    companies = {c['id']: c['name'] for c in crm_svc.search_companies(g.tenant)}
    contacts = crm_svc.list_contacts(g.tenant)
    metrics = svc.funnel_metrics(g.tenant, active_pl['id'])
    board = {s['id']: [] for s in active_pl['stages']}
    for d in deals:
        d = dict(d)
        d['amount_formatted'] = Money(d['cents']).formatted()
        d['company_name'] = companies.get(d['company_id'], 'Empresa')
        board.setdefault(d['stage_id'], []).append(d)
    return render_template(
        'sales/index.html',
        pipelines=pipelines,
        active_pl=active_pl,
        board=board,
        deals=[dict(d, amount_formatted=Money(d['cents']).formatted(), company_name=companies.get(d['company_id'], 'Empresa')) for d in deals],
        companies=crm_svc.search_companies(g.tenant),
        contacts=contacts,
        metrics=metrics,
        view_mode=view_mode,
        editable=can_module(Module.SALES, Action.WRITE),
    )


@bp.post('/pipelines')
@require_module(Module.SALES, Action.WRITE)
def create_pipeline():
    try:
        pl = _svc().create_pipeline(g.tenant, g.uid, g.user_email, request.form.get('name', ''), request.form.get('stages_csv', ''), request.form.get('assignees_csv', ''))
        flash(f"Pipeline criado: {pl['name']}.", 'success')
        return redirect(url_for('.index', pipeline_id=pl['id']), code=303)
    except InputError as exc:
        flash(str(exc), 'error')
        return redirect(url_for('.index'), code=303)


@bp.post('/oportunidades')
@require_module(Module.SALES, Action.WRITE)
def create_deal():
    pl_id = request.form.get('pipeline_id', '')
    try:
        dms = request.form.getlist('decision_makers')
        _svc().create_deal(g.tenant, g.uid, g.user_email, pl_id, request.form.get('company_id', ''), dms, request.form.get('title', ''), request.form.get('amount', ''), request.form.get('source', ''))
        flash('Oportunidade criada com atribuição automática.', 'success')
    except (InputError, LookupError) as exc:
        flash(str(exc), 'error')
    return redirect(url_for('.index', pipeline_id=pl_id), code=303)


@bp.post('/oportunidades/<deal_id>/mover')
@require_module(Module.SALES, Action.WRITE)
def move_deal(deal_id: str):
    pl_id = request.form.get('pipeline_id', '')
    try:
        _svc().move_deal(g.tenant, g.uid, g.user_email, deal_id, request.form.get('stage_id', ''), request.form.get('loss_reason', ''))
        flash('Etapa atualizada.', 'success')
    except (InputError, LookupError) as exc:
        flash(str(exc), 'error')
    return redirect(url_for('.index', pipeline_id=pl_id), code=303)


@bp.post('/oportunidades/<deal_id>/tarefas')
@require_module(Module.SALES, Action.WRITE)
def add_task(deal_id: str):
    pl_id = request.form.get('pipeline_id', '')
    try:
        _svc().add_task(g.tenant, g.uid, g.user_email, deal_id, request.form.get('title', ''), request.form.get('due_at', ''))
        flash('Tarefa vinculada à oportunidade.', 'success')
    except (InputError, LookupError) as exc:
        flash(str(exc), 'error')
    return redirect(url_for('.index', pipeline_id=pl_id), code=303)
