from typing import Any
from ...core.store import TenantStore


class StoreCRMRepository:
    def __init__(self, store: TenantStore) -> None:
        self.store = store

    def list_companies(self, tenant_id: str) -> list[dict[str, Any]]:
        return self.store.list_records(tenant_id, 'crm', 'companies')

    def get_company(self, tenant_id: str, company_id: str) -> dict[str, Any] | None:
        return self.store.get_record(tenant_id, 'crm', 'companies', company_id)

    def save_company(self, tenant_id: str, company_id: str, data: dict[str, Any]) -> dict[str, Any]:
        return self.store.put_record(tenant_id, 'crm', 'companies', company_id, data)

    def list_contacts(self, tenant_id: str) -> list[dict[str, Any]]:
        return self.store.list_records(tenant_id, 'crm', 'contacts')

    def get_contact(self, tenant_id: str, contact_id: str) -> dict[str, Any] | None:
        return self.store.get_record(tenant_id, 'crm', 'contacts', contact_id)

    def save_contact(self, tenant_id: str, contact_id: str, data: dict[str, Any]) -> dict[str, Any]:
        return self.store.put_record(tenant_id, 'crm', 'contacts', contact_id, data)

    def delete_contact(self, tenant_id: str, contact_id: str) -> bool:
        return self.store.delete_record(tenant_id, 'crm', 'contacts', contact_id)

    def list_entities(self, tenant_id: str, entity: str) -> list[dict[str, Any]]:
        return self.store.list_records(tenant_id, 'crm', entity)

    def save_entity(self, tenant_id: str, entity: str, item_id: str, data: dict[str, Any]) -> dict[str, Any]:
        return self.store.put_record(tenant_id, 'crm', entity, item_id, data)
