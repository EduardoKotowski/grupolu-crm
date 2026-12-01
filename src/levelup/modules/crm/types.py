from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class Company:
    id: str
    tenant_id: str
    name: str
    sector: str = ''
    cnpj: str = ''
    website: str = ''
    owner: str = ''
    tags: tuple[str, ...] = ()
    custom_fields: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Contact:
    id: str
    tenant_id: str
    company_id: str
    name: str
    email: str = ''
    phone: str = ''
    role_title: str = ''
    owner: str = ''
    tags: tuple[str, ...] = ()
    dnd_channels: tuple[str, ...] = ()
    opt_in_channels: tuple[str, ...] = ()
    consent_evidence: str = ''
    custom_fields: dict[str, str] = field(default_factory=dict)
    merged_into: str = ''
