import os
import re
import secrets
from datetime import datetime, timezone

from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request, url_for
from itsdangerous import BadData, URLSafeTimedSerializer

from app import authenticated, csrf, db
from .rules import NEXT, RuleError, check_send

blueprint = Blueprint('conversations', __name__, url_prefix='/conversas', template_folder='templates')
ACTIONS = frozenset(('begin','state','receive','consent','template','reply','note'))


def signer():
    return URLSafeTimedSerializer(current_app.secret_key, salt='levelup-conversation-sim-v1')


def value(key, limit, required=True):
    result = request.form.get(key, '').strip()
    if len(result) > limit or (required and not result) or '\x00' in result:
        raise RuleError('Campo inválido: ' + key)
    return result


def phone():
    result = value('phone',16)
    if not re.fullmatch(r'[+][1-9][0-9]{7,14}', result):
        raise RuleError('Use um número fictício em formato internacional, como +5511999990000.')
    return result


@blueprint.before_request
@authenticated
def authorize():
    member = db().execute('SELECT email FROM members WHERE tenant_id=%s AND id=%s', (g.member['tenant_id'],g.member['id'])).fetchone()
    db().rollback()
    if not member or member['email'] != os.getenv('CRM_BOOTSTRAP_EMAIL','').strip().lower():
        abort(403)


@blueprint.get('/')
def index():
    tenant = g.member['tenant_id']
    with db().transaction():
        channel = db().execute('SELECT * FROM crm_sim_channel WHERE tenant_id=%s',(tenant,)).fetchone()
        threads = db().execute('SELECT * FROM crm_sim_thread WHERE tenant_id=%s ORDER BY last_customer DESC NULLS LAST, phone LIMIT 50',(tenant,)).fetchall()
        selected = next((t for t in threads if t['phone']==request.args.get('phone')), None)
        if selected is None and threads:
            selected = threads[0]
        messages = db().execute('SELECT kind,body,created_at FROM crm_sim_message WHERE tenant_id=%s AND phone=%s ORDER BY id DESC LIMIT 100',(tenant,selected['phone'])).fetchall() if selected else []
        templates = db().execute('SELECT name FROM crm_sim_template WHERE tenant_id=%s ORDER BY name LIMIT 100',(tenant,)).fetchall()
    return render_template('conversation_inbox.html', channel=channel, threads=threads, selected=selected, messages=list(reversed(messages)), templates=templates, states=NEXT, csrf=csrf(), submission=lambda action: signer().dumps([g.member['id'],action,secrets.token_hex(16)]))


def apply(conn, tenant, action):
    channel = conn.execute('SELECT * FROM crm_sim_channel WHERE tenant_id=%s FOR UPDATE',(tenant,)).fetchone()
    if action == 'begin':
        number,mode = phone(),value('mode',20)
        if mode not in ('cloud','coexistencia') or (channel and (channel['state']!='desconectado' or channel['number']!=number)):
            raise RuleError('Desconecte antes de reconectar. Neste simulador, mantenha o mesmo número.')
        updated = conn.execute("INSERT INTO crm_sim_channel(tenant_id,number,mode,state) VALUES (%s,%s,%s,'pendente') ON CONFLICT (tenant_id) DO UPDATE SET mode=EXCLUDED.mode,state='pendente' WHERE crm_sim_channel.state='desconectado' AND crm_sim_channel.number=EXCLUDED.number RETURNING tenant_id",(tenant,number,mode)).fetchone()
        if not updated:
            raise RuleError('A conexão já foi iniciada.')
        return mode
    if action == 'state':
        target = value('target',20)
        if not channel or target not in NEXT[channel['state']]:
            raise RuleError('Transição inválida.')
        conn.execute('UPDATE crm_sim_channel SET state=%s WHERE tenant_id=%s',(target,tenant))
        return target
    if action == 'template':
        name,body = value('name',80),value('body',2000)
        conn.execute('INSERT INTO crm_sim_template(tenant_id,name,body) VALUES (%s,%s,%s) ON CONFLICT (tenant_id,name) DO UPDATE SET body=EXCLUDED.body',(tenant,name,body))
        return name
    contact = phone()
    if action in ('receive','consent'):
        conn.execute('INSERT INTO crm_sim_thread(tenant_id,phone) VALUES (%s,%s) ON CONFLICT DO NOTHING',(tenant,contact))
    thread = conn.execute('SELECT * FROM crm_sim_thread WHERE tenant_id=%s AND phone=%s FOR UPDATE',(tenant,contact)).fetchone()
    if not thread:
        raise RuleError('Conversa não encontrada.')
    if action == 'consent':
        choice,evidence = value('choice',3),value('evidence',240)
        if choice not in ('in','out'):
            raise RuleError('Preferência inválida.')
        conn.execute('UPDATE crm_sim_thread SET consent=%s WHERE tenant_id=%s AND phone=%s',(choice=='in',tenant,contact))
        return contact+' · '+choice+' · '+evidence
    if action == 'receive':
        kind,body = value('kind',12),value('body',2000)
        if not channel or channel['state']!='ativo' or kind not in ('cliente','aplicativo') or (kind=='aplicativo' and channel['mode']!='coexistencia'):
            raise RuleError('Ative o canal e selecione uma origem compatível com o modo de conexão.')
        if kind == 'cliente':
            conn.execute('UPDATE crm_sim_thread SET last_customer=clock_timestamp() WHERE tenant_id=%s AND phone=%s',(tenant,contact))
    elif action == 'note':
        kind,body = 'nota',value('body',2000)
    else:
        name = value('template',80,False)
        check_send(state=channel['state'] if channel else None,sends=channel['sends'] if channel else 0,consent=thread['consent'],last_customer=thread['last_customer'],now=datetime.now(timezone.utc),template=bool(name))
        if name:
            item = conn.execute('SELECT body FROM crm_sim_template WHERE tenant_id=%s AND name=%s',(tenant,name)).fetchone()
            if not item:
                raise RuleError('Modelo simulado não encontrado.')
            body = item['body']
        else:
            body = value('body',2000)
        kind = 'envio'
        conn.execute('UPDATE crm_sim_channel SET sends=sends+1 WHERE tenant_id=%s',(tenant,))
    conn.execute('INSERT INTO crm_sim_message(tenant_id,phone,kind,body) VALUES (%s,%s,%s,%s)',(tenant,contact,kind,body))
    return contact


@blueprint.post('/<action>')
def mutate(action):
    if action not in ACTIONS:
        abort(404)
    tenant,member = g.member['tenant_id'],g.member['id']
    try:
        try:
            claim = signer().loads(value('submission',512),max_age=8*3600)
        except BadData as exc:
            raise RuleError('Formulário expirado. Tente novamente.') from exc
        if not isinstance(claim,list) or len(claim)!=3 or claim[:2]!=[member,action] or not isinstance(claim[2],str) or not re.fullmatch('[0-9a-f]{32}',claim[2]):
            raise RuleError('Formulário inválido.')
        with db().transaction():
            conn = db()
            inserted = conn.execute('INSERT INTO crm_submissions(member_id,nonce) VALUES (%s,%s) ON CONFLICT DO NOTHING RETURNING nonce',(member,'simulation:'+claim[2])).fetchone()
            if inserted:
                evidence = apply(conn,tenant,action)
                conn.execute('INSERT INTO crm_sim_audit(tenant_id,actor_id,event,evidence) VALUES (%s,%s,%s,%s)',(tenant,member,action,evidence))
        flash('Operação simulada registrada.' if inserted else 'Este envio já foi processado.')
    except RuleError as exc:
        flash(str(exc),'error')
    return redirect(url_for('.index',phone=request.form.get('phone','')[:16]),code=303)
