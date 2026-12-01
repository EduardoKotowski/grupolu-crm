from pathlib import Path

import click

from deployment import app, db
from conversations.web import blueprint

app.register_blueprint(blueprint)


@app.cli.command('init-conversations')
def init_conversations():
    schema = Path(__file__).with_name('conversations') / 'schema.sql'
    with db().transaction():
        db().execute('SELECT pg_advisory_xact_lock(642806017)')
        db().execute(schema.read_text(encoding='utf-8'))
    click.echo('Conversas: esquema de simulação pronto.')


@app.after_request
def link_inbox(response):
    if response.status_code == 200 and response.mimetype == 'text/html':
        from flask import request, url_for
        if request.endpoint == 'home':
            response.set_data(response.get_data(as_text=True).replace(
                '<a href="#auditoria">Auditoria</a>',
                f'<a href="{url_for("conversations.index")}">Conversas</a><a href="#auditoria">Auditoria</a>', 1
            ))
    return response
