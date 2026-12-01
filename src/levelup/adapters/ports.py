from dataclasses import dataclass
from typing import Protocol


class WhatsAppPort(Protocol):
    simulated: bool
    def start_embedded_signup(self, tenant_id: str, number: str, mode: str) -> dict: ...
    def send_message(self, tenant_id: str, number: str, to: str, body: str, template: str = '') -> dict: ...


class EmailPort(Protocol):
    simulated: bool
    def send_email(self, tenant_id: str, sender: str, to: str, subject: str, body: str) -> dict: ...
    def verify_domain(self, tenant_id: str, domain: str) -> dict: ...


class TelephonyPort(Protocol):
    simulated: bool
    def provision_number(self, tenant_id: str, area_code: str) -> dict: ...
    def place_call(self, tenant_id: str, from_number: str, to_number: str) -> dict: ...


class PaymentPort(Protocol):
    simulated: bool
    def create_charge(self, tenant_id: str, gateway: str, cents: int, method: str, description: str) -> dict: ...


class CalendarSyncPort(Protocol):
    simulated: bool
    def sync_provider(self, tenant_id: str, provider: str, calendar_id: str) -> dict: ...


class AIPort(Protocol):
    simulated: bool
    def generate(self, tenant_id: str, task: str, prompt: str, byo_key: str = '') -> dict: ...


class SocialPort(Protocol):
    simulated: bool
    def publish_post(self, tenant_id: str, network: str, content: str) -> dict: ...


@dataclass(frozen=True, slots=True)
class AdapterRegistry:
    whatsapp: WhatsAppPort
    email: EmailPort
    telephony: TelephonyPort
    payments: PaymentPort
    calendar: CalendarSyncPort
    ai: AIPort
    social: SocialPort
