import threading
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
from threading import RLock
from typing import Any, Iterator, Protocol


class TenantStore(Protocol):
    @contextmanager
    def transaction(self) -> Iterator[None]: ...
    def list_records(self, tenant_id: str, module: str, entity: str) -> list[dict[str, Any]]: ...
    def get_record(self, tenant_id: str, module: str, entity: str, record_id: str) -> dict[str, Any] | None: ...
    def put_record(self, tenant_id: str, module: str, entity: str, record_id: str, data: dict[str, Any]) -> dict[str, Any]: ...
    def delete_record(self, tenant_id: str, module: str, entity: str, record_id: str) -> bool: ...
    def delete_tenant_data(self, tenant_id: str) -> int: ...
    def get_global(self, bucket: str, key: str) -> dict[str, Any] | None: ...
    def list_global(self, bucket: str) -> list[dict[str, Any]]: ...
    def put_global(self, bucket: str, key: str, data: dict[str, Any]) -> dict[str, Any]: ...
    def delete_global(self, bucket: str, key: str) -> bool: ...


class MemoryStore:
    """Thread-safe, transactional in-memory repository backend for mocks & tests."""

    def __init__(self) -> None:
        self._lock = RLock()
        self._records: dict[tuple[str, str, str, str], dict[str, Any]] = {}
        self._globals: dict[tuple[str, str], dict[str, Any]] = {}

    @contextmanager
    def transaction(self) -> Iterator[None]:
        with self._lock:
            snap_records = deepcopy(self._records)
            snap_globals = deepcopy(self._globals)
            try:
                yield
            except Exception:
                self._records = snap_records
                self._globals = snap_globals
                raise

    def list_records(self, tenant_id: str, module: str, entity: str) -> list[dict[str, Any]]:
        if not tenant_id:
            raise ValueError('tenant_id obrigatório.')
        with self._lock:
            return [
                deepcopy(v)
                for (t, m, e, _), v in self._records.items()
                if t == tenant_id and m == module and e == entity
            ]

    def get_record(self, tenant_id: str, module: str, entity: str, record_id: str) -> dict[str, Any] | None:
        if not tenant_id:
            raise ValueError('tenant_id obrigatório.')
        with self._lock:
            row = self._records.get((tenant_id, module, entity, record_id))
            return deepcopy(row) if row is not None else None

    def put_record(self, tenant_id: str, module: str, entity: str, record_id: str, data: dict[str, Any]) -> dict[str, Any]:
        if not tenant_id:
            raise ValueError('tenant_id obrigatório.')
        with self._lock:
            saved = deepcopy(data)
            saved['id'] = record_id
            saved['tenant_id'] = tenant_id
            saved.setdefault('created_at', datetime.now(timezone.utc).isoformat())
            saved['updated_at'] = datetime.now(timezone.utc).isoformat()
            self._records[(tenant_id, module, entity, record_id)] = saved
            return deepcopy(saved)

    def delete_record(self, tenant_id: str, module: str, entity: str, record_id: str) -> bool:
        if not tenant_id:
            raise ValueError('tenant_id obrigatório.')
        with self._lock:
            return self._records.pop((tenant_id, module, entity, record_id), None) is not None

    def delete_tenant_data(self, tenant_id: str) -> int:
        with self._lock:
            keys = [k for k in self._records if k[0] == tenant_id]
            for k in keys:
                del self._records[k]
            return len(keys)

    def get_global(self, bucket: str, key: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._globals.get((bucket, key))
            return deepcopy(row) if row is not None else None

    def list_global(self, bucket: str) -> list[dict[str, Any]]:
        with self._lock:
            return [deepcopy(v) for (b, _), v in self._globals.items() if b == bucket]

    def put_global(self, bucket: str, key: str, data: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            saved = deepcopy(data)
            saved['id'] = key
            self._globals[(bucket, key)] = saved
            return deepcopy(saved)

    def delete_global(self, bucket: str, key: str) -> bool:
        with self._lock:
            return self._globals.pop((bucket, key), None) is not None


class PostgresStore:
    """Thread-safe PostgreSQL implementation of TenantStore using levelup_v2 schema."""

    def __init__(self, dsn: str) -> None:
        self.dsn = dsn
        self._local = threading.local()

    def _connect(self):
        import psycopg
        from psycopg.rows import dict_row
        conn = getattr(self._local, 'conn', None)
        if conn is None or conn.closed or conn.broken:
            conn = psycopg.connect(self.dsn, row_factory=dict_row, autocommit=True, connect_timeout=8)
            self._local.conn = conn
        return conn

    @contextmanager
    def transaction(self) -> Iterator[None]:
        conn = self._connect()
        with conn.transaction():
            yield

    def init_schema(self, sql_text: str) -> None:
        conn = self._connect()
        with conn.transaction():
            conn.execute('SELECT pg_advisory_xact_lock(82441171)')
            conn.execute(sql_text)

    def list_records(self, tenant_id: str, module: str, entity: str) -> list[dict[str, Any]]:
        conn = self._connect()
        rows = conn.execute(
            'SELECT data FROM levelup_v2.module_records WHERE tenant_id=%s AND module=%s AND entity=%s ORDER BY updated_at DESC, id DESC LIMIT 1000',
            (tenant_id, module, entity),
        ).fetchall()
        return [dict(r['data']) for r in rows]

    def get_record(self, tenant_id: str, module: str, entity: str, record_id: str) -> dict[str, Any] | None:
        conn = self._connect()
        row = conn.execute(
            'SELECT data FROM levelup_v2.module_records WHERE tenant_id=%s AND module=%s AND entity=%s AND id=%s',
            (tenant_id, module, entity, record_id),
        ).fetchone()
        return dict(row['data']) if row else None

    def put_record(self, tenant_id: str, module: str, entity: str, record_id: str, data: dict[str, Any]) -> dict[str, Any]:
        from psycopg.types.json import Jsonb
        conn = self._connect()
        saved = deepcopy(data)
        saved['id'] = record_id
        saved['tenant_id'] = tenant_id
        now = datetime.now(timezone.utc).isoformat()
        saved.setdefault('created_at', now)
        saved['updated_at'] = now
        conn.execute(
            '''INSERT INTO levelup_v2.module_records (tenant_id, module, entity, id, data, updated_at)
               VALUES (%s, %s, %s, %s, %s, now())
               ON CONFLICT (tenant_id, module, entity, id)
               DO UPDATE SET data = EXCLUDED.data, updated_at = now()''',
            (tenant_id, module, entity, record_id, Jsonb(saved)),
        )
        return saved

    def delete_record(self, tenant_id: str, module: str, entity: str, record_id: str) -> bool:
        conn = self._connect()
        cur = conn.execute(
            'DELETE FROM levelup_v2.module_records WHERE tenant_id=%s AND module=%s AND entity=%s AND id=%s',
            (tenant_id, module, entity, record_id),
        )
        return cur.rowcount > 0

    def delete_tenant_data(self, tenant_id: str) -> int:
        conn = self._connect()
        cur = conn.execute('DELETE FROM levelup_v2.module_records WHERE tenant_id=%s', (tenant_id,))
        return cur.rowcount

    def get_global(self, bucket: str, key: str) -> dict[str, Any] | None:
        conn = self._connect()
        row = conn.execute('SELECT data FROM levelup_v2.global_records WHERE bucket=%s AND id=%s', (bucket, key)).fetchone()
        return dict(row['data']) if row else None

    def list_global(self, bucket: str) -> list[dict[str, Any]]:
        conn = self._connect()
        rows = conn.execute('SELECT data FROM levelup_v2.global_records WHERE bucket=%s ORDER BY id LIMIT 1000', (bucket,)).fetchall()
        return [dict(r['data']) for r in rows]

    def put_global(self, bucket: str, key: str, data: dict[str, Any]) -> dict[str, Any]:
        from psycopg.types.json import Jsonb
        conn = self._connect()
        saved = deepcopy(data)
        saved['id'] = key
        conn.execute(
            '''INSERT INTO levelup_v2.global_records (bucket, id, data)
               VALUES (%s, %s, %s)
               ON CONFLICT (bucket, id) DO UPDATE SET data = EXCLUDED.data''',
            (bucket, key, Jsonb(saved)),
        )
        return saved

    def delete_global(self, bucket: str, key: str) -> bool:
        conn = self._connect()
        cur = conn.execute('DELETE FROM levelup_v2.global_records WHERE bucket=%s AND id=%s', (bucket, key))
        return cur.rowcount > 0
