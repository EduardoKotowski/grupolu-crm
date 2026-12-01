import hmac
import os
import re
import secrets
from datetime import datetime, timedelta
from decimal import Decimal
from functools import wraps

import click
import psycopg
from flask import Flask, abort, g, redirect, render_template, request, session, url_for
from psycopg.rows import dict_row
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
secret = os.getenv('CRM_SECRET', '')
if len(secret) < 32:
    raise RuntimeError('CRM_SECRET precisa ter pelo menos 32 caracteres aleatórios.')
app.config.update(
    SECRET_KEY=secret, SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax',
    SESSION_COOKIE_SECURE=os.getenv('CRM_SECURE_COOKIE', '1') == '1',
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8), MAX_CONTENT_LENGTH=65536,
    TRUSTED_HOSTS=[s.strip() for s in os.getenv('CRM_HOSTS', 'localhost,127.0.0.1').split(',') if s.strip()],
)
STAGES = {'new':'Prospecção','qualified':'Qualificação','proposal':'Proposta','negotiation':'Negociação','won':'Ganha','lost':'Perdida'}
KINDS = {'task':'Tarefa','meeting':'Agendamento interno','interaction':'Interação manual','proposal':'Registro de proposta'}
CHANNELS = {'email':'E-mail','whatsapp':'WhatsApp','call':'Ligação','note':'Nota'}


def db():
    if 'db' not in g:
        dsn = os.environ['DATABASE_URL']
        g.db = psycopg.connect(dsn, row_factory=dict_row, connect_timeout=8)
    return g.db


@app.teardown_appcontext
def close_db(_error):
    conn = g.pop('db', None)
    if conn is not None:
        conn.close()


@app.cli.command('init-db')
def init_db():
    email = os.getenv('CRM_BOOTSTRAP_EMAIL', '').strip().lower()
    password = os.getenv('CRM_BOOTSTRAP_PASSWORD', '')
    with db().transaction():
        db().execute('SELECT pg_advisory_xact_lock(642806017)')
        with app.open_resource('schema.sql', mode='r') as schema:
            db().execute(schema.read())
        if db().execute('SELECT 1 FROM members LIMIT 1').fetchone() is None:
            if not valid_email(email) or not 14 <= len(password) <= 128:
                raise click.ClickException('Na primeira inicialização, configure CRM_BOOTSTRAP_EMAIL e CRM_BOOTSTRAP_PASSWORD (14–128 caracteres).')
            tenant = db().execute('INSERT INTO tenants(name) VALUES (%s) RETURNING id', ('Level Up — Homologação',)).fetchone()['id']
            db().execute('INSERT INTO members(tenant_id,email,password_hash) VALUES (%s,%s,%s)', (tenant, email, generate_password_hash(password)))
    click.echo('Banco inicializado.')


def valid_email(value):
    return len(value) <= 254 and re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', value) is not None


def csrf():
    if 'csrf' not in session:
        session['csrf'] = secrets.token_urlsafe(32)
    return session['csrf']


@app.before_request
def validate_csrf():
    if request.method == 'POST':
        token = session.get('csrf', '')
        if not token or not hmac.compare_digest(token.encode(), request.form.get('csrf', '').encode()):
            abort(400, 'Formulário inválido ou expirado. Recarregue a página.')


@app.after_request
def headers(response):
    response.headers['Cache-Control'] = 'no-store'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'same-origin'
    response.headers['Content-Security-Policy'] = "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
    return response


def authenticated(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        member = session.get('member')
        if not isinstance(member, int):
            return redirect(url_for('login'))
        with db().transaction():
            g.member = db().execute('SELECT m.id,m.tenant_id,t.name AS tenant FROM members m JOIN tenants t ON t.id=m.tenant_id WHERE m.id=%s', (member,)).fetchone()
        if g.member is None:
            session.clear()
            return redirect(url_for('login'))
        return fn(*args, **kwargs)
    return wrapped


def field(name, limit=120, required=True):
    value = request.form.get(name, '').strip()
    if len(value) > limit or (required and not value):
        abort(400, f'Campo inválido: {name}.')
    return value


def identifier(name):
    raw = field(name, 18)
    if not re.fullmatch(r'[1-9][0-9]{0,17}', raw):
        abort(400, 'Identificador inválido.')
    return int(raw)


def own_id(name):
    queries = {'company':'SELECT id FROM companies WHERE tenant_id=%s AND id=%s', 'deal':'SELECT id FROM deals WHERE tenant_id=%s AND id=%s'}
    value = identifier(name)
    if db().execute(queries[name], (g.member['tenant_id'], value)).fetchone() is None:
        abort(404)
    return value


def audit(event, obj):
    db().execute('INSERT INTO audit_log(tenant_id,actor_id,event,object_id) VALUES (%s,%s,%s,%s)', (g.member['tenant_id'], g.member['id'], event, obj))


@app.template_filter()
def brl(value):
    return 'R$ ' + f'{value:,.2f}'.replace(',', '_').replace('.', ',').replace('_', '.')


@app.get('/healthz')
def health():
    return {'status':'ok'}


@app.route('/login', methods=['GET','POST'])
def login():
    error = ''
    if request.method == 'POST':
        email = field('email', 254).lower()
        password = request.form.get('password', '')
        if not 1 <= len(password) <= 128:
            abort(400, 'Senha inválida.')
        with db().transaction():
            member = db().execute('SELECT id,password_hash FROM members WHERE email=%s', (email,)).fetchone()
        if member and check_password_hash(member['password_hash'], password):
            session.clear()
            session['member'] = member['id']
            session.permanent = True
            return redirect(url_for('home'), code=303)
        error = 'E-mail ou senha inválidos.'
    return render_template('index.html', token=csrf(), member=None, error=error)


@app.post('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'), code=303)


@app.get('/')
@authenticated
def home():
    tenant = (g.member['tenant_id'],)
    with db().transaction():
        companies = db().execute('SELECT id,name,sector FROM companies WHERE tenant_id=%s ORDER BY name,id', tenant).fetchall()
        contacts = db().execute('SELECT c.name,c.email,c.job_title,p.name AS company FROM contacts c JOIN companies p ON (p.tenant_id,p.id)=(c.tenant_id,c.company_id) WHERE c.tenant_id=%s ORDER BY c.name,c.id', tenant).fetchall()
        deals = db().execute('SELECT d.*,p.name AS company FROM deals d JOIN companies p ON (p.tenant_id,p.id)=(d.tenant_id,d.company_id) WHERE d.tenant_id=%s ORDER BY d.id DESC', tenant).fetchall()
        activities = db().execute("SELECT a.*,d.title AS deal,to_char(a.scheduled_at AT TIME ZONE 'America/Sao_Paulo','DD/MM/YYYY HH24:MI') AS schedule FROM activities a JOIN deals d ON (d.tenant_id,d.id)=(a.tenant_id,a.deal_id) WHERE a.tenant_id=%s ORDER BY a.id DESC LIMIT 50", tenant).fetchall()
        logs = db().execute('SELECT event,object_id,created_at FROM audit_log WHERE tenant_id=%s ORDER BY id DESC LIMIT 15', tenant).fetchall()
    board = {stage:[] for stage in STAGES}
    sources = {}
    opened = won = Decimal('0')
    for deal in deals:
        board[deal['stage']].append(deal)
        if deal['stage'] == 'won':
            won += deal['amount']
        elif deal['stage'] != 'lost':
            opened += deal['amount']
            sources[deal['source']] = sources.get(deal['source'], Decimal('0')) + deal['amount']
    return render_template('index.html', token=csrf(), member=g.member, companies=companies, contacts=contacts, deals=deals, activities=activities, logs=logs, board=board, stages=STAGES, kinds=KINDS, channels=CHANNELS, opened=opened, won=won, sources=sorted(sources.items()))


@app.post('/write/<action>')
@authenticated
def write(action):
    tenant = g.member['tenant_id']
    anchors = {'company':'cadastros','contact':'cadastros','deal':'pipeline','stage':'pipeline','activity':'atividades','done':'atividades'}
    if action not in anchors:
        abort(404)
    with db().transaction():
        if action == 'company':
            row = db().execute('INSERT INTO companies(tenant_id,name,sector) VALUES (%s,%s,%s) RETURNING id', (tenant, field('name'), field('sector', required=False))).fetchone()
            audit('Empresa criada', row['id'])
        elif action == 'contact':
            company = own_id('company')
            email = field('email', 254, False).lower()
            if email and not valid_email(email):
                abort(400, 'E-mail inválido.')
            row = db().execute('INSERT INTO contacts(tenant_id,company_id,name,email,job_title) VALUES (%s,%s,%s,%s,%s) RETURNING id', (tenant, company, field('name'), email, field('job_title', required=False))).fetchone()
            audit('Contato criado', row['id'])
        elif action == 'deal':
            company = own_id('company')
            raw = field('amount', 16).replace(',', '.')
            if not re.fullmatch(r'[0-9]{1,12}(\.[0-9]{1,2})?', raw):
                abort(400, 'Valor inválido. Use, por exemplo, 1250,00.')
            row = db().execute('INSERT INTO deals(tenant_id,company_id,title,amount,source) VALUES (%s,%s,%s,%s,%s) RETURNING id', (tenant, company, field('title'), Decimal(raw), field('source', 80, False) or 'Não informada')).fetchone()
            audit('Oportunidade criada', row['id'])
        elif action == 'stage':
            deal, stage = own_id('deal'), field('stage', 20)
            if stage not in STAGES:
                abort(400, 'Etapa inválida.')
            previous = db().execute('SELECT stage FROM deals WHERE tenant_id=%s AND id=%s FOR UPDATE', (tenant, deal)).fetchone()['stage']
            if previous != stage:
                db().execute('UPDATE deals SET stage=%s WHERE tenant_id=%s AND id=%s', (stage, tenant, deal))
                audit(f'Etapa: {STAGES[previous]} → {STAGES[stage]}', deal)
                if stage == 'proposal':
                    row = db().execute("INSERT INTO activities(tenant_id,deal_id,kind,title,scheduled_at,rule_key) VALUES (%s,%s,'task','Acompanhar proposta',now()+interval '24 hours','proposal-v1') ON CONFLICT (tenant_id,deal_id,rule_key) DO NOTHING RETURNING id", (tenant, deal)).fetchone()
                    if row:
                        audit('Follow-up automático criado', row['id'])
        elif action == 'activity':
            deal, kind = own_id('deal'), field('kind', 20)
            if kind not in KINDS:
                abort(400, 'Tipo inválido.')
            raw = field('scheduled_at', 16, False)
            date = None
            if raw:
                try:
                    date = datetime.strptime(raw, '%Y-%m-%dT%H:%M')
                except ValueError:
                    abort(400, 'Data inválida.')
            if kind == 'meeting' and date is None:
                abort(400, 'Informe a data do agendamento.')
            detail = field('detail', 2500, False)
            if kind == 'interaction':
                channel = field('channel', 20)
                if channel not in CHANNELS:
                    abort(400, 'Canal inválido.')
                detail = f'{CHANNELS[channel]}: {detail}'
            row = db().execute("INSERT INTO activities(tenant_id,deal_id,kind,title,detail,scheduled_at) VALUES (%s,%s,%s,%s,%s,%s::timestamp AT TIME ZONE 'America/Sao_Paulo') RETURNING id", (tenant, deal, kind, field('title'), detail, date)).fetchone()
            audit('Atividade registrada', row['id'])
        elif action == 'done':
            row = db().execute("UPDATE activities SET done=true WHERE tenant_id=%s AND id=%s AND kind IN ('task','meeting') AND NOT done RETURNING id", (tenant, identifier('activity'))).fetchone()
            if row:
                audit('Atividade concluída', row['id'])
    return redirect(url_for('home', _anchor=anchors[action]), code=303)
