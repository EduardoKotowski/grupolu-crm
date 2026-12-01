from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import StrEnum


class ChannelKind(StrEnum):
    WHATSAPP = 'whatsapp'
    EMAIL = 'email'
    SMS = 'sms'
    MESSENGER = 'messenger'
    INSTAGRAM = 'instagram'
    GOOGLE_BUSINESS = 'google_business'
    WEBCHAT = 'webchat'
    VOICE = 'voice'


class FieldType(StrEnum):
    TEXT = 'text'
    NUMBER = 'number'
    DATE = 'date'
    SELECT = 'select'
    MULTISELECT = 'multiselect'
    FILE = 'file'
    CURRENCY = 'currency'


@dataclass(frozen=True, slots=True)
class Money:
    cents: int
    currency: str = 'BRL'

    def formatted(self) -> str:
        val = self.cents / 100
        br = f'{val:,.2f}'.replace(',', '_').replace('.', ',').replace('_', '.')
        return f'R$ {br}' if self.currency == 'BRL' else f'{self.currency} {val:,.2f}'


@dataclass(frozen=True, slots=True)
class ConsentRecord:
    channel: ChannelKind
    opt_in: bool
    dnd: bool = False
    evidence: str = ''
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass(frozen=True, slots=True)
class CustomFieldDef:
    key: str
    label: str
    field_type: FieldType
    options: tuple[str, ...] = ()
    required: bool = False


@dataclass(frozen=True, slots=True)
class AuditRecord:
    id: str
    tenant_id: str
    actor_id: str
    actor_email: str
    module: str
    action: str
    object_id: str
    detail: str
    created_at: str
