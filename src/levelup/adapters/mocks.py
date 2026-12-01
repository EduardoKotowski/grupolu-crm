from uuid import uuid4

from .ports import AdapterRegistry


class MockWhatsAppAdapter:
    simulated = True

    def start_embedded_signup(self, tenant_id: str, number: str, mode: str) -> dict:
        return {'provider': 'meta_cloud_api_mock', 'waba_id': f'waba-{uuid4().hex[:8]}', 'number': number, 'mode': mode, 'status': 'sincronizando'}

    def send_message(self, tenant_id: str, number: str, to: str, body: str, template: str = '') -> dict:
        return {'provider_id': f'wamid.mock.{uuid4().hex[:12]}', 'status': 'aceita_simulacao', 'template': template}


class MockEmailAdapter:
    simulated = True

    def send_email(self, tenant_id: str, sender: str, to: str, subject: str, body: str) -> dict:
        return {'message_id': f'mail.mock.{uuid4().hex[:10]}', 'status': 'simulado'}

    def verify_domain(self, tenant_id: str, domain: str) -> dict:
        return {'domain': domain, 'spf': 'simulado_ok', 'dkim': 'simulado_ok', 'dmarc': 'simulado_ok'}


class MockTelephonyAdapter:
    simulated = True

    def provision_number(self, tenant_id: str, area_code: str) -> dict:
        return {'number': f'+55{area_code or "11"}3000{str(uuid4().int)[:4]}', 'status': 'ativo_simulado'}

    def place_call(self, tenant_id: str, from_number: str, to_number: str) -> dict:
        return {'call_sid': f'call.mock.{uuid4().hex[:10]}', 'status': 'simulada'}


class MockPaymentAdapter:
    simulated = True

    def create_charge(self, tenant_id: str, gateway: str, cents: int, method: str, description: str) -> dict:
        return {'charge_id': f'pay.mock.{uuid4().hex[:10]}', 'gateway': gateway, 'method': method, 'status': 'pendente_simulado'}


class MockCalendarSyncAdapter:
    simulated = True

    def sync_provider(self, tenant_id: str, provider: str, calendar_id: str) -> dict:
        return {'provider': provider, 'calendar_id': calendar_id, 'status': 'sincronizado_simulado'}


class MockAIAdapter:
    simulated = True

    def generate(self, tenant_id: str, task: str, prompt: str, byo_key: str = '') -> dict:
        source = 'byo_key_simulada' if byo_key else 'orquestrador_levelup_simulado'
        return {
            'source': source,
            'text': f'[Simulação IA · {task}] Resposta gerada para: {prompt[:160]}',
            'tokens': min(1200, max(60, len(prompt) * 2)),
        }


class MockSocialAdapter:
    simulated = True

    def publish_post(self, tenant_id: str, network: str, content: str) -> dict:
        return {'post_id': f'soc.mock.{uuid4().hex[:10]}', 'network': network, 'status': 'agendado_simulado'}


def MockAdapters() -> AdapterRegistry:
    return AdapterRegistry(
        whatsapp=MockWhatsAppAdapter(),
        email=MockEmailAdapter(),
        telephony=MockTelephonyAdapter(),
        payments=MockPaymentAdapter(),
        calendar=MockCalendarSyncAdapter(),
        ai=MockAIAdapter(),
        social=MockSocialAdapter(),
    )
