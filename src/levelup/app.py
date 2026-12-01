import os
from datetime import timedelta
from pathlib import Path

import click
from flask import Flask, redirect, render_template, url_for

from .core.identity import configure
from .modules.crm.web import crm
from .persistence import connection

ROOT = Path(__file__).resolve().parent


def create_app(config=None):
    app = Flask(__name__, static_folder=str(ROOT / 'design_system/static'), static_url_path='/design', template_folder=str(ROOT / 'design_system/templates'))
    app.config.update(SECRET_KEY=os.getenv('CRM_SECRET'), DATABASE_URL=os.getenv('LEVELUP_REBUILD_DATABASE_URL'), TRUSTED_HOSTS=[host.strip() for host in os.getenv('CRM_HOSTS','localhost,127.0.0.1').split(',') if host.strip()], SESSION_COOKIE_NAME='levelup_rebuild', SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax', SESSION_COOKIE_SECURE=os.getenv('CRM_SECURE_COOKIE','1') == '1', PERMANENT_SESSION_LIFETIME=timedelta(hours=8), MAX_CONTENT_LENGTH=65536)
    if config:
        app.config.update(config)
    if not app.secret_key or len(app.secret_key) < 32 or not app.config['DATABASE_URL']:
        raise RuntimeError('Configure CRM_SECRET (32+ caracteres) e LEVELUP_REBUILD_DATABASE_URL.')
    configure(app)
    app.register_blueprint(crm)

    @app.get('/')
    def home():
        return redirect(url_for('crm.index'))

    @app.cli.command('init-rebuild')
    def init_rebuild():
        with connection() as db:
            db.execute('SELECT pg_advisory_xact_lock(82441171)')
            db.execute((ROOT / 'schema.sql').read_text(encoding='utf-8'))
        click.echo('Esquema levelup_v2 inicializado.')

    @app.after_request
    def headers(response):
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Referrer-Policy'] = 'same-origin'
        response.headers['Content-Security-Policy'] = "default-src 'none'; style-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
        return response

    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(500)
    def error(exc):
        titles = {400:'Formulário inválido',403:'Sem permissão',404:'Registro não encontrado',500:'Não foi possível concluir a operação'}
        return render_template('status.html',title=titles[exc.code]),exc.code

    return app
