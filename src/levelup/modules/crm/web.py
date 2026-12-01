from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from ...core.access.policy import Action, Module, Resource, allowed
from ...persistence import connection
from .postgres import PostgresCRM
from .service import CRM, Invalid

crm = Blueprint('crm',__name__,url_prefix='/empresas',template_folder='templates')


def permitted(action):
    return allowed(g.actor,action,Resource(Module.CRM,str(g.tenant)))


@crm.route('/',methods=['GET','POST'])
def index():
    write = request.method == 'POST'
    if not permitted(Action.WRITE if write else Action.READ):
        abort(403)
    query = request.args.get('q','')
    try:
        with connection() as db:
            service = CRM(PostgresCRM(db,g.tenant,g.uid))
            if write:
                key = service.add_company(request.form.get('name',''),request.form.get('sector',''))
                return redirect(url_for('.detail',key=key),code=303)
            rows = service.search(query)
    except Invalid as exc:
        if not write:
            abort(400)
        flash(str(exc),'error')
        return redirect(url_for('.index'),code=303)
    return render_template('crm.html',rows=rows,query=query,editable=permitted(Action.WRITE))


@crm.route('/<int:key>', methods=['GET','POST'])
def detail(key):
    write = request.method == 'POST'
    if not permitted(Action.WRITE if write else Action.READ):
        abort(403)
    if not 0 < key <= 9223372036854775807:
        abort(404)
    try:
        with connection() as db:
            repo = PostgresCRM(db,g.tenant,g.uid)
            if write:
                CRM(repo).add_contact(key,request.form.get('name',''),request.form.get('email',''),request.form.get('title',''))
                return redirect(url_for('.detail',key=key),code=303)
            company = repo.company(key)
            if company is None:
                abort(404)
            contacts = repo.contacts(key)
    except LookupError:
        abort(404)
    except Invalid as exc:
        flash(str(exc),'error')
        return redirect(url_for('.detail',key=key),code=303)
    return render_template('crm.html',company=company,contacts=contacts,editable=permitted(Action.WRITE))
