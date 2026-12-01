from datetime import datetime, timezone
from uuid import uuid4

from .store import TenantStore


class AuditService:
    def __init__(self, store: TenantStore) -> None:
        self.store = store

    def record(self, tenant_id: str, actor_id: str, actor_email: str, module: str, action: str, object_id: str, detail: str = '') -> str:
        entry_id = str(uuid4())
        self.store.put_record(
            tenant_id,
            'administration',
            'audit_log',
            entry_id,
            {
                'actor_id': actor_id,
                'actor_email': actor_email,
                'module': module,
                'action': action,
                'object_id': object_id,
                'detail': detail[:400],
                'at': datetime.now(timezone.utc).isoformat(),
            },
        )
        return entry_id

    def recent(self, tenant_id: str, limit: int = 100) -> list[dict]:
        rows = self.store.list_records(tenant_id, 'administration', 'audit_log')
        rows.sort(key=lambda r: r.get('at', ''), reverse=True)
        return rows[:limit]
