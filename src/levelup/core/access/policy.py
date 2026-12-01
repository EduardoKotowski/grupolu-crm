from dataclasses import dataclass, field
from enum import Enum


class Module(str, Enum):
    CRM = 'crm'
    SALES = 'sales'
    CONVERSATIONS = 'conversations'
    TELEPHONY = 'telephony'
    EMAIL_MARKETING = 'email_marketing'
    BULK_MESSAGING = 'bulk_messaging'
    WORKFLOWS = 'workflows'
    SITES_FUNNELS = 'sites_funnels'
    FORMS = 'forms'
    SCHEDULING = 'scheduling'
    BILLING = 'billing'
    MEMBERSHIPS = 'memberships'
    REPUTATION = 'reputation'
    SOCIAL_PLANNER = 'social_planner'
    AFFILIATES = 'affiliates'
    AI = 'ai'
    REPORTING = 'reporting'
    AGENCY = 'agency'
    MOBILE = 'mobile'
    INTEGRATIONS = 'integrations'
    ADMINISTRATION = 'administration'


class Role(str, Enum):
    SUPER_ADMIN = 'super_admin'
    AGENCY_ADMIN = 'agency_admin'
    ADMIN = 'admin'
    MANAGER = 'manager'
    SELLER = 'seller'
    AGENT = 'agent'


class Action(str, Enum):
    READ = 'read'
    WRITE = 'write'
    MANAGE = 'manage'


class ResourceKind(str, Enum):
    MODULE = 'module'
    PIPELINE = 'pipeline'
    CALENDAR = 'calendar'
    USER = 'user'


@dataclass(frozen=True, slots=True)
class Grant:
    module: Module
    action: Action
    kind: ResourceKind = ResourceKind.MODULE
    resource_id: str | None = None


@dataclass(frozen=True, slots=True)
class Membership:
    tenant_id: str
    role: Role
    grants: frozenset[Grant] = field(default_factory=frozenset)


@dataclass(frozen=True, slots=True)
class Principal:
    user_id: str
    active: bool = True
    platform_admin: bool = False
    managed_agencies: frozenset[str] = field(default_factory=frozenset)
    memberships: tuple[Membership, ...] = ()


@dataclass(frozen=True, slots=True)
class Resource:
    module: Module
    tenant_id: str | None = None
    agency_id: str | None = None
    kind: ResourceKind = ResourceKind.MODULE
    resource_id: str | None = None


TENANT_ROLES = frozenset({Role.ADMIN, Role.MANAGER, Role.SELLER, Role.AGENT})
MANAGING_MODULES = frozenset({Module.AGENCY, Module.ADMINISTRATION})
SCOPED_MODULES = {
    ResourceKind.PIPELINE: Module.SALES,
    ResourceKind.CALENDAR: Module.SCHEDULING,
    ResourceKind.USER: Module.ADMINISTRATION,
}


def default_grants_for_role(role: Role) -> frozenset[Grant]:
    if role is Role.ADMIN:
        return frozenset(Grant(m, a) for m in Module if m is not Module.AGENCY for a in (Action.READ, Action.WRITE))
    if role is Role.MANAGER:
        return frozenset(Grant(m, a) for m in Module if m is not Module.AGENCY for a in (Action.READ, Action.WRITE))
    if role is Role.SELLER:
        mods = (Module.CRM, Module.SALES, Module.CONVERSATIONS, Module.TELEPHONY, Module.SCHEDULING,
                Module.BILLING, Module.FORMS, Module.AI, Module.REPORTING, Module.MOBILE)
        return frozenset(Grant(m, a) for m in mods for a in (Action.READ, Action.WRITE))
    if role is Role.AGENT:
        mods = (Module.CRM, Module.CONVERSATIONS, Module.TELEPHONY, Module.SCHEDULING, Module.REPUTATION, Module.AI, Module.MOBILE)
        return frozenset(Grant(m, a) for m in mods for a in (Action.READ, Action.WRITE))
    return frozenset()


def allowed(principal: Principal, action: Action, resource: Resource) -> bool:
    if not principal.active or not principal.user_id:
        return False
    if not isinstance(action, Action) or not isinstance(resource.module, Module):
        return False
    if not isinstance(resource.kind, ResourceKind):
        return False
    if resource.kind is ResourceKind.MODULE:
        if resource.resource_id is not None:
            return False
    elif not resource.resource_id or SCOPED_MODULES.get(resource.kind) is not resource.module:
        return False

    if resource.tenant_id is None:
        if resource.module not in MANAGING_MODULES or resource.kind is not ResourceKind.MODULE:
            return False
        if resource.agency_id is None:
            return principal.platform_admin
        return bool(resource.agency_id and resource.agency_id in principal.managed_agencies)

    if not resource.tenant_id or resource.module is Module.AGENCY:
        return False
    memberships = [m for m in principal.memberships if m.tenant_id == resource.tenant_id]
    if len(memberships) != 1:
        return False
    membership = memberships[0]
    if not isinstance(membership.role, Role) or membership.role not in TENANT_ROLES:
        return False
    if membership.role is Role.ADMIN:
        return True
    if action is Action.MANAGE:
        return False
    return Grant(resource.module, action, resource.kind, resource.resource_id) in membership.grants
