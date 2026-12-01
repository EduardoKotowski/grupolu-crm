import hashlib
import hmac
import secrets
from uuid import uuid4

from werkzeug.security import check_password_hash, generate_password_hash

from ..access.policy import Action, Grant, Membership, Module, Principal, Role, default_grants_for_role
from ..store import TenantStore
from ...domain.validation import InputError, clean_email, clean_text


def _pbkdf2_pure(password: bytes, salt: bytes, iterations: int = 10000) -> bytes:
    u = hmac.new(password, salt + b'\x00\x00\x00\x01', hashlib.sha256).digest()
    res = bytearray(u)
    for _ in range(iterations - 1):
        u = hmac.new(password, u, hashlib.sha256).digest()
        for i in range(len(res)):
            res[i] ^= u[i]
    return bytes(res)


def hash_password(password: str) -> str:
    if hasattr(hashlib, 'scrypt'):
        return generate_password_hash(password)
    salt = secrets.token_hex(16)
    digest = _pbkdf2_pure(password.encode('utf-8'), salt.encode('utf-8')).hex()
    return f'pure_pbkdf2:sha256:10000${salt}${digest}'


def verify_password(stored_hash: str, password: str) -> bool:
    if stored_hash.startswith('pure_pbkdf2:'):
        try:
            header, salt, expected = stored_hash.split('$', 2)
            iter_s = header.split(':')[2]
            digest = _pbkdf2_pure(password.encode('utf-8'), salt.encode('utf-8'), int(iter_s)).hex()
            return hmac.compare_digest(digest, expected)
        except Exception:
            return False
    return check_password_hash(stored_hash, password)


class AuthService:
    def __init__(self, store: TenantStore) -> None:
        self.store = store
        self._dummy_hash = hash_password(secrets.token_urlsafe(32))

    def bootstrap_defaults(self, email: str, password: str) -> dict | None:
        if self.store.list_global('users'):
            return None
        if not email or not 12 <= len(password) <= 128:
            return None
        email = clean_email(email, required=True)
        agency_id = 'agency-levelup'
        tenant_id = 'tenant-levelup-demo'
        self.store.put_global('agencies', agency_id, {
            'name': 'Grupo Level Up',
            'domain': 'painel.grupolu.com',
            'brand_name': 'Level Up CRM',
            'logo_mark': 'LU',
            'primary_color': '#6633b9',
            'saas_mode': True,
            'status': 'active',
        })
        self.store.put_global('tenants', tenant_id, {
            'agency_id': agency_id,
            'name': 'Level Up — Operação Principal',
            'sector': 'Consultoria e Tecnologia B2B',
            'plan': 'Enterprise B2B',
            'status': 'active',
            'suspended': False,
        })
        user_id = str(uuid4())
        user = {
            'email': email,
            'name': 'Eduardo Kotowski',
            'password_hash': hash_password(password),
            'active': True,
            'platform_admin': True,
            'managed_agencies': [agency_id],
            'two_factor_enabled': False,
            'two_factor_secret': '',
            'sso_provider': '',
            'lang': 'pt-BR',
            'memberships': [{'tenant_id': tenant_id, 'role': Role.ADMIN.value, 'grants': []}],
        }
        self.store.put_global('users', user_id, user)
        self.store.put_global('users_by_email', email, {'user_id': user_id})
        return user

    def create_user(self, email: str, name: str, password: str, tenant_id: str, role: Role,
                    platform_admin: bool = False, agency_ids: list[str] | None = None) -> str:
        email = clean_email(email, required=True)
        name = clean_text(name, 120)
        if not 12 <= len(password) <= 128:
            raise InputError('A senha deve ter de 12 a 128 caracteres.')
        if self.store.get_global('users_by_email', email):
            raise InputError('E-mail já cadastrado.')
        uid = str(uuid4())
        self.store.put_global('users', uid, {
            'email': email,
            'name': name,
            'password_hash': hash_password(password),
            'active': True,
            'platform_admin': platform_admin,
            'managed_agencies': list(agency_ids or []),
            'two_factor_enabled': False,
            'two_factor_secret': '',
            'sso_provider': '',
            'lang': 'pt-BR',
            'memberships': [{'tenant_id': tenant_id, 'role': role.value, 'grants': []}] if tenant_id else [],
        })
        self.store.put_global('users_by_email', email, {'user_id': uid})
        return uid

    def authenticate(self, email: str, password: str, otp_code: str = '') -> dict | None:
        email = email.strip().lower()
        ref = self.store.get_global('users_by_email', email)
        user = self.store.get_global('users', ref['user_id']) if ref else None
        ok = verify_password(user['password_hash'] if user else self._dummy_hash, password or '')
        if not ok or not user or not user.get('active', True):
            return None
        if user.get('two_factor_enabled'):
            expected = user.get('two_factor_secret', '')
            if not otp_code or otp_code.strip() != expected:
                return {'requires_2fa': True, 'user_id': user['id']}
        return user

    def toggle_2fa(self, user_id: str, enabled: bool, code: str = '') -> dict:
        user = self.store.get_global('users', user_id)
        if not user:
            raise InputError('Usuário não encontrado.')
        user['two_factor_enabled'] = enabled
        user['two_factor_secret'] = clean_text(code or '123456', 12) if enabled else ''
        return self.store.put_global('users', user_id, user)

    def build_principal(self, user: dict) -> Principal:
        memberships = []
        for m in user.get('memberships', []):
            role = Role(m['role'])
            custom_grants = {
                Grant(Module(g['module']), Action(g['action']))
                for g in m.get('grants', [])
            }
            grants = frozenset(custom_grants) if custom_grants else default_grants_for_role(role)
            memberships.append(Membership(m['tenant_id'], role, grants))
        return Principal(
            user_id=user['id'],
            active=bool(user.get('active', True)),
            platform_admin=bool(user.get('platform_admin', False)),
            managed_agencies=frozenset(user.get('managed_agencies', [])),
            memberships=tuple(memberships),
        )

    def available_tenants(self, user: dict) -> list[dict]:
        all_tenants = {t['id']: t for t in self.store.list_global('tenants')}
        managed = set(user.get('managed_agencies', []))
        allowed_ids = {m['tenant_id'] for m in user.get('memberships', [])}
        out = []
        for tid, t in all_tenants.items():
            if tid in allowed_ids or user.get('platform_admin') or t.get('agency_id') in managed:
                out.append(t)
        return out
