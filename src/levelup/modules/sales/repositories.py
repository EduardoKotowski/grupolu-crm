from typing import Any
from ...core.store import TenantStore


class StoreSalesRepository:
    def __init__(self, store: TenantStore) -> None:
        self.store = store

    def list_pipelines(self, tenant_id: str) -> list[dict[str, Any]]:
        return self.store.list_records(tenant_id, 'sales', 'pipelines')

    def get_pipeline(self, tenant_id: str, pipeline_id: str) -> dict[str, Any] | None:
        return self.store.get_record(tenant_id, 'sales', 'pipelines', pipeline_id)

    def save_pipeline(self, tenant_id: str, pipeline_id: str, data: dict[str, Any]) -> dict[str, Any]:
        return self.store.put_record(tenant_id, 'sales', 'pipelines', pipeline_id, data)

    def list_deals(self, tenant_id: str) -> list[dict[str, Any]]:
        return self.store.list_records(tenant_id, 'sales', 'deals')

    def get_deal(self, tenant_id: str, deal_id: str) -> dict[str, Any] | None:
        return self.store.get_record(tenant_id, 'sales', 'deals', deal_id)

    def save_deal(self, tenant_id: str, deal_id: str, data: dict[str, Any]) -> dict[str, Any]:
        return self.store.put_record(tenant_id, 'sales', 'deals', deal_id, data)
