from flask import Blueprint, current_app, jsonify, request

bp = Blueprint('api_v1', __name__, url_prefix='/api/v1')


@bp.get('/openapi.json')
def openapi():
    return jsonify({
        'openapi': '3.1.0',
        'info': {'title': 'Level Up CRM API', 'version': '1.0.0'},
        'paths': {
            '/api/v1/contacts': {'get': {'summary': 'Listar contatos da subconta'}},
            '/api/v1/deals': {'get': {'summary': 'Listar oportunidades da subconta'}},
            '/api/v1/webhooks/inbound/{tenant_id}': {'post': {'summary': 'Webhook de entrada para automações'}},
        },
    })


def _auth_tenant(scope: str) -> str | None:
    tenant = request.headers.get('X-Tenant-Id', '')
    auth = request.headers.get('Authorization', '')
    if not tenant or not auth.startswith('Bearer '):
        return None
    token = auth[7:].strip()
    if current_app.extensions['services']['integrations'].verify_api_key(tenant, token, scope):
        return tenant
    return None


@bp.get('/contacts')
def list_contacts():
    tenant = _auth_tenant('crm:read')
    if not tenant:
        return jsonify({'error': 'unauthorized'}), 401
    return jsonify({'items': current_app.extensions['services']['crm'].list_contacts(tenant)})


@bp.get('/deals')
def list_deals():
    tenant = _auth_tenant('sales:read')
    if not tenant:
        return jsonify({'error': 'unauthorized'}), 401
    return jsonify({'items': current_app.extensions['services']['sales'].repo.list_deals(tenant)})


@bp.post('/webhooks/inbound/<tenant_id>')
def inbound_webhook(tenant_id: str):
    payload = request.get_json(silent=True) or {}
    return jsonify(current_app.extensions['services']['integrations'].receive_inbound_webhook(tenant_id, payload)), 202
