"""Entrada de homologação: layout Level Up e gravações idempotentes."""
import re
import secrets
from functools import wraps
from pathlib import Path

import click
from flask import abort, redirect, request, session, url_for
from itsdangerous import BadData, URLSafeTimedSerializer
from jinja2 import ChoiceLoader, FileSystemLoader

from app import app, db

app.jinja_loader = ChoiceLoader([
    FileSystemLoader(str(Path(__file__).resolve().parent / 'levelup_templates')),
    app.jinja_loader,
])
ANCHORS = {'company': 'cadastros', 'contact': 'cadastros', 'deal': 'pipeline',
           'stage': 'pipeline', 'activity': 'atividades', 'done': 'atividades'}
MAX_AGE = 8 * 60 * 60
signer = URLSafeTimedSerializer(app.secret_key, salt='levelup-crm-submission-v1')


@app.cli.command('init-submissions')
def init_submissions():
    with db().transaction():
        db().execute('SELECT pg_advisory_xact_lock(642806017)')
        db().execute('''CREATE TABLE IF NOT EXISTS crm_submissions (
            member_id bigint NOT NULL REFERENCES members(id) ON DELETE CASCADE,
            nonce text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (member_id, nonce)
        )''')
        db().execute('CREATE INDEX IF NOT EXISTS crm_submissions_created_at_idx ON crm_submissions(created_at)')
        db().execute("DELETE FROM crm_submissions WHERE created_at < now() - interval '1 day'")
    click.echo('Proteção contra reenvio inicializada.')


@app.template_global()
def submission_token(action):
    return signer.dumps([session.get('member'), action, secrets.token_hex(16)])


class UnsuccessfulWrite(Exception):
    def __init__(self, response):
        self.response = response


def once_per_submission(view):
    @wraps(view)
    def wrapped(action):
        member = session.get('member')
        if action not in ANCHORS or type(member) is not int:
            return view(action)
        token = request.form.get('submission', '')
        if not token or len(token) > 512:
            abort(400, 'Recarregue o painel para atualizar o formulário.')
        try:
            signed = signer.loads(token, max_age=MAX_AGE)
        except BadData:
            abort(400, 'Formulário inválido ou expirado. Recarregue o painel.')
        if not isinstance(signed, list) or len(signed) != 3 or signed[:2] != [member, action]:
            abort(400, 'Formulário inválido para esta sessão ou operação.')
        nonce = signed[2]
        if not isinstance(nonce, str) or not re.fullmatch('[0-9a-f]{32}', nonce):
            abort(400, 'Identificador de envio inválido.')
        try:
            with db().transaction():
                conn = db()
                actor = conn.execute('SELECT id FROM members WHERE id=%s FOR KEY SHARE', (member,)).fetchone()
                if actor is None:
                    session.clear()
                    return redirect(url_for('login'), code=303)
                claimed = conn.execute('''INSERT INTO crm_submissions(member_id, nonce) VALUES (%s,%s)
                    ON CONFLICT (member_id, nonce) DO NOTHING RETURNING nonce''', (member, nonce)).fetchone()
                if claimed is None:
                    return redirect(url_for('home', _anchor=ANCHORS[action]), code=303)
                result = app.make_response(view(action))
                if result.status_code != 303:
                    raise UnsuccessfulWrite(result)
                return result
        except UnsuccessfulWrite as failure:
            return failure.response
    return wrapped


# O before_request original continua validando CSRF antes da rota.
app.view_functions['write'] = once_per_submission(app.view_functions['write'])
