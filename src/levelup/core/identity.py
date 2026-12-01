import hmac
import re
import secrets

import click
from flask import abort, flash, g, redirect, render_template, request, session, url_for
from psycopg.errors import UniqueViolation
from werkzeug.security import check_password_hash, generate_password_hash

from .access.policy import Action, Grant, Membership, Module, Principal, Role
from ..persistence import connection


def configure(app):
    dummy = generate_password_hash(secrets.token_urlsafe(32))

    @app.template_global()
    def csrf():
        if 'csrf' not in session:
            session['csrf'] = secrets.token_urlsafe(32)
        return session['csrf']

    @app.before_request
    def identify():
        g.actor = None
        if request.method == 'POST':
            token = session.get('csrf', '')
            if not token or not hmac.compare_digest(token.encode(), request.form.get('csrf', '').encode()):
                abort(400)
        if request.endpoint in (None, 'login', 'static'):
            return None
        uid, tenant = session.get('uid'), session.get('tenant')
        if type(uid) is int and type(tenant) is int:
            with connection() as db:
                row = db.execute('SELECT m.role,a.name FROM levelup_v2.memberships m JOIN levelup_v2.accounts a ON a.id=m.tenant_id WHERE m.tenant_id=%s AND m.user_id=%s',(tenant,uid)).fetchone()
            if row:
                role = Role(row['role'])
                grants = {Grant(Module.CRM,Action.READ)}
                if role in (Role.MANAGER,Role.SELLER):
                    grants.add(Grant(Module.CRM,Action.WRITE))
                g.actor = Principal(str(uid), memberships=(Membership(str(tenant),role,frozenset(grants)),))
                g.uid,g.tenant,g.account_name = uid,tenant,row['name']
                return None
        session.clear()
        return redirect(url_for('login'))

    @app.route('/login', methods=['GET','POST'])
    def login():
        if request.method == 'POST':
            email = request.form.get('email','').strip().lower()
            password = request.form.get('password','')
            if len(email) <= 254 and chr(0) not in email and 1 <= len(password) <= 128:
                with connection() as db:
                    user = db.execute('SELECT id,password_hash FROM levelup_v2.users WHERE email=%s',(email,)).fetchone()
                    if check_password_hash(user['password_hash'] if user else dummy,password) and user:
                        memberships = db.execute('SELECT tenant_id FROM levelup_v2.memberships WHERE user_id=%s LIMIT 2',(user['id'],)).fetchall()
                        if len(memberships) == 1:
                            session.clear()
                            session.update(uid=user['id'],tenant=memberships[0]['tenant_id'])
                            session.permanent = True
                            return redirect(url_for('crm.index'),code=303)
            flash('E-mail ou senha inválidos.','error')
        return render_template('login.html')

    @app.post('/logout')
    def logout():
        session.clear()
        return redirect(url_for('login'),code=303)

    @app.cli.command('provision-account')
    @click.option('--account',prompt='Nome da subconta')
    @click.option('--email',prompt='E-mail')
    @click.password_option('--password',prompt='Senha')
    def provision(account,email,password):
        account,email = account.strip(),email.strip().lower()
        if not 1 <= len(account) <= 120 or chr(0) in account or len(email) > 254 or chr(0) in email or not re.fullmatch(r'[^@\s]+@[^@\s]+[.][^@\s]+',email):
            raise click.ClickException('Nome ou e-mail inválido.')
        if not 14 <= len(password) <= 128:
            raise click.ClickException('Use uma senha de 14 a 128 caracteres.')
        try:
            with connection() as db:
                tenant = db.execute('INSERT INTO levelup_v2.accounts(name) VALUES (%s) RETURNING id',(account,)).fetchone()['id']
                uid = db.execute('INSERT INTO levelup_v2.users(email,password_hash) VALUES (%s,%s) RETURNING id',(email,generate_password_hash(password))).fetchone()['id']
                db.execute("INSERT INTO levelup_v2.memberships(tenant_id,user_id,role) VALUES (%s,%s,'admin')",(tenant,uid))
        except UniqueViolation:
            raise click.ClickException('E-mail já cadastrado.') from None
        click.echo('Subconta criada.')
