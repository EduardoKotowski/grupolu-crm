import csv
import io
from datetime import datetime, timezone
from uuid import uuid4

from ...core.audit import AuditService
from ...domain.events import DomainEvent, EventBus
from ...domain.validation import InputError, clean_email, clean_phone, clean_slug, clean_text
from .ports import CRMRepository


class CRMService:
    def __init__(self, repo: CRMRepository, audit: AuditService, bus: EventBus) -> None:
        self.repo = repo
        self.audit = audit
        self.bus = bus

    def search_companies(self, tenant_id: str, query: str = '', tag: str = '') -> list[dict]:
        q = clean_text(query, 120, False, 'busca').lower()
        t = clean_text(tag, 60, False, 'tag').lower()
        rows = self.repo.list_companies(tenant_id)
        out = []
        for r in rows:
            if q and q not in r.get('name', '').lower() and q not in r.get('sector', '').lower():
                continue
            if t and t not in [x.lower() for x in r.get('tags', [])]:
                continue
            out.append(r)
        out.sort(key=lambda x: x.get('name', '').lower())
        return out

    def create_company(self, tenant_id: str, actor_id: str, actor_email: str, name: str, sector: str = '',
                       cnpj: str = '', website: str = '', owner: str = '', tags: str = '',
                       custom_fields: dict | None = None) -> dict:
        cid = str(uuid4())
        tag_list = [clean_text(x, 40, False) for x in tags.split(',') if x.strip()]
        item = self.repo.save_company(tenant_id, cid, {
            'name': clean_text(name, 120, True, 'nome da empresa'),
            'sector': clean_text(sector, 120, False, 'setor'),
            'cnpj': clean_text(cnpj, 24, False, 'CNPJ'),
            'website': clean_text(website, 200, False, 'site'),
            'owner': clean_text(owner, 120, False, 'responsável'),
            'tags': tag_list,
            'custom_fields': dict(custom_fields or {}),
        })
        self.audit.record(tenant_id, actor_id, actor_email, 'crm', 'company.created', cid, item['name'])
        self.bus.publish(DomainEvent(tenant_id, 'crm.company.created', {'company_id': cid, 'name': item['name']}))
        return item

    def update_company(self, tenant_id: str, actor_id: str, actor_email: str, company_id: str,
                       name: str, sector: str = '', owner: str = '', tags: str = '') -> dict:
        existing = self.repo.get_company(tenant_id, company_id)
        if not existing:
            raise LookupError('Empresa não encontrada.')
        existing['name'] = clean_text(name, 120, True, 'nome')
        existing['sector'] = clean_text(sector, 120, False, 'setor')
        existing['owner'] = clean_text(owner, 120, False, 'responsável')
        if tags:
            existing['tags'] = [clean_text(x, 40, False) for x in tags.split(',') if x.strip()]
        saved = self.repo.save_company(tenant_id, company_id, existing)
        self.audit.record(tenant_id, actor_id, actor_email, 'crm', 'company.updated', company_id, saved['name'])
        return saved

    def list_contacts(self, tenant_id: str, company_id: str = '', query: str = '', tag: str = '') -> list[dict]:
        q = clean_text(query, 120, False).lower()
        t = clean_text(tag, 60, False).lower()
        rows = [c for c in self.repo.list_contacts(tenant_id) if not c.get('merged_into')]
        out = []
        for c in rows:
            if company_id and c.get('company_id') != company_id:
                continue
            if q and q not in c.get('name', '').lower() and q not in c.get('email', '').lower() and q not in c.get('phone', '').lower():
                continue
            if t and t not in [x.lower() for x in c.get('tags', [])]:
                continue
            out.append(c)
        out.sort(key=lambda x: x.get('name', '').lower())
        return out

    def create_contact(self, tenant_id: str, actor_id: str, actor_email: str, company_id: str,
                       name: str, email: str = '', phone: str = '', role_title: str = '',
                       owner: str = '', tags: str = '', opt_in_whatsapp: bool = False,
                       consent_evidence: str = '', custom_fields: dict | None = None) -> dict:
        if not self.repo.get_company(tenant_id, company_id):
            raise LookupError('Empresa vinculada não encontrada.')
        em = clean_email(email, False)
        ph = clean_phone(phone, False)
        for existing in self.repo.list_contacts(tenant_id):
            if existing.get('merged_into'):
                continue
            if (em and existing.get('email') == em) or (ph and existing.get('phone') == ph):
                raise InputError('Duplicidade detectada: já existe contato com este e-mail ou telefone nesta subconta.')
        pid = str(uuid4())
        tag_list = [clean_text(x, 40, False) for x in tags.split(',') if x.strip()]
        item = self.repo.save_contact(tenant_id, pid, {
            'company_id': company_id,
            'name': clean_text(name, 120, True, 'nome do contato'),
            'email': em,
            'phone': ph,
            'role_title': clean_text(role_title, 120, False, 'cargo'),
            'owner': clean_text(owner, 120, False, 'responsável'),
            'tags': tag_list,
            'opt_in_channels': ['whatsapp'] if opt_in_whatsapp else [],
            'dnd_channels': [],
            'consent_evidence': clean_text(consent_evidence, 240, False, 'evidência LGPD'),
            'custom_fields': dict(custom_fields or {}),
            'merged_into': '',
        })
        self.add_timeline(tenant_id, actor_id, actor_email, company_id, pid, 'contato', f'Contato criado: {item["name"]}')
        self.bus.publish(DomainEvent(tenant_id, 'crm.contact.created', {'contact_id': pid, 'company_id': company_id, 'tags': tag_list}))
        return item

    def update_consent(self, tenant_id: str, actor_id: str, actor_email: str, contact_id: str,
                       channel: str, opt_in: bool, dnd: bool, evidence: str) -> dict:
        c = self.repo.get_contact(tenant_id, contact_id)
        if not c or c.get('merged_into'):
            raise LookupError('Contato não encontrado.')
        ch = clean_slug(channel, 30)
        ev = clean_text(evidence, 240, True, 'evidência de consentimento')
        opt = set(c.get('opt_in_channels', []))
        dnd_set = set(c.get('dnd_channels', []))
        if opt_in:
            opt.add(ch)
        else:
            opt.discard(ch)
        if dnd:
            dnd_set.add(ch)
        else:
            dnd_set.discard(ch)
        c['opt_in_channels'] = sorted(opt)
        c['dnd_channels'] = sorted(dnd_set)
        c['consent_evidence'] = ev
        saved = self.repo.save_contact(tenant_id, contact_id, c)
        self.add_timeline(tenant_id, actor_id, actor_email, c['company_id'], contact_id, 'lgpd', f'{ch}: opt_in={opt_in}, dnd={dnd} ({ev})')
        return saved

    def merge_contacts(self, tenant_id: str, actor_id: str, actor_email: str, source_id: str, target_id: str) -> dict:
        if source_id == target_id:
            raise InputError('Escolha dois contatos diferentes para mesclar.')
        src = self.repo.get_contact(tenant_id, source_id)
        dst = self.repo.get_contact(tenant_id, target_id)
        if not src or not dst or src.get('merged_into') or dst.get('merged_into'):
            raise LookupError('Contato de origem ou destino não encontrado.')
        dst['email'] = dst.get('email') or src.get('email', '')
        dst['phone'] = dst.get('phone') or src.get('phone', '')
        dst['role_title'] = dst.get('role_title') or src.get('role_title', '')
        dst['tags'] = sorted(set(dst.get('tags', [])) | set(src.get('tags', [])))
        dst['opt_in_channels'] = sorted(set(dst.get('opt_in_channels', [])) | set(src.get('opt_in_channels', [])))
        src['merged_into'] = target_id
        self.repo.save_contact(tenant_id, source_id, src)
        saved = self.repo.save_contact(tenant_id, target_id, dst)
        self.add_timeline(tenant_id, actor_id, actor_email, dst['company_id'], target_id, 'mesclagem', f'Contato {src["name"]} mesclado em {dst["name"]}')
        return saved

    def define_custom_field(self, tenant_id: str, actor_id: str, actor_email: str, key: str, label: str, field_type: str, options: str = '') -> dict:
        k = clean_slug(key, 60)
        lbl = clean_text(label, 80)
        ft = clean_slug(field_type, 24)
        if ft not in {'text', 'number', 'date', 'select', 'multiselect', 'file', 'currency'}:
            raise InputError('Tipo de campo personalizado inválido.')
        opts = [clean_text(x, 60, False) for x in options.split(',') if x.strip()]
        item = self.repo.save_entity(tenant_id, 'custom_fields', k, {'key': k, 'label': lbl, 'field_type': ft, 'options': opts})
        self.audit.record(tenant_id, actor_id, actor_email, 'crm', 'custom_field.saved', k, lbl)
        return item

    def set_custom_value(self, tenant_id: str, actor_id: str, actor_email: str, key: str, value: str) -> dict:
        k = clean_slug(key, 60)
        val = clean_text(value, 500)
        item = self.repo.save_entity(tenant_id, 'custom_values', k, {'key': k, 'value': val})
        self.audit.record(tenant_id, actor_id, actor_email, 'crm', 'custom_value.saved', k, val)
        return item

    def resolve_variables(self, tenant_id: str, template_text: str, contact: dict | None = None, company: dict | None = None) -> str:
        out = template_text
        if contact:
            out = out.replace('{{contact.name}}', contact.get('name', '')).replace('{{contact.email}}', contact.get('email', '')).replace('{{contact.phone}}', contact.get('phone', ''))
        if company:
            out = out.replace('{{company.name}}', company.get('name', '')).replace('{{company.sector}}', company.get('sector', ''))
        for cv in self.repo.list_entities(tenant_id, 'custom_values'):
            out = out.replace('{{custom.' + cv['key'] + '}}', cv.get('value', ''))
        return out

    def save_smart_list(self, tenant_id: str, actor_id: str, actor_email: str, name: str, tag_filter: str = '', query_filter: str = '') -> dict:
        lid = str(uuid4())
        item = self.repo.save_entity(tenant_id, 'smart_lists', lid, {
            'name': clean_text(name, 80),
            'tag_filter': clean_text(tag_filter, 60, False),
            'query_filter': clean_text(query_filter, 120, False),
        })
        self.audit.record(tenant_id, actor_id, actor_email, 'crm', 'smart_list.created', lid, item['name'])
        return item

    def add_timeline(self, tenant_id: str, actor_id: str, actor_email: str, company_id: str, contact_id: str, kind: str, summary: str, attachment_name: str = '') -> dict:
        tid = str(uuid4())
        item = self.repo.save_entity(tenant_id, 'timeline', tid, {
            'company_id': company_id,
            'contact_id': contact_id,
            'kind': clean_text(kind, 30),
            'summary': clean_text(summary, 2000),
            'attachment_name': clean_text(attachment_name, 140, False),
            'at': datetime.now(timezone.utc).isoformat(),
            'actor_email': actor_email,
        })
        self.audit.record(tenant_id, actor_id, actor_email, 'crm', f'timeline.{kind}', tid, summary[:80])
        return item

    def bulk_add_tag(self, tenant_id: str, actor_id: str, actor_email: str, contact_ids: list[str], tag: str) -> int:
        t = clean_text(tag, 40)
        count = 0
        for cid in contact_ids:
            c = self.repo.get_contact(tenant_id, cid)
            if c and not c.get('merged_into'):
                tags = sorted(set(c.get('tags', [])) | {t})
                c['tags'] = tags
                self.repo.save_contact(tenant_id, cid, c)
                count += 1
        self.audit.record(tenant_id, actor_id, actor_email, 'crm', 'contacts.bulk_tag', t, f'{count} contatos')
        return count

    def import_csv(self, tenant_id: str, actor_id: str, actor_email: str, company_id: str, csv_text: str) -> dict:
        if not self.repo.get_company(tenant_id, company_id):
            raise LookupError('Empresa destino não encontrada.')
        reader = csv.DictReader(io.StringIO(csv_text.strip()))
        created, skipped = 0, 0
        for row in reader:
            name = (row.get('name') or row.get('nome') or '').strip()
            email = (row.get('email') or '').strip()
            phone = (row.get('phone') or row.get('telefone') or '').strip()
            role = (row.get('role') or row.get('cargo') or '').strip()
            if not name:
                skipped += 1
                continue
            try:
                self.create_contact(tenant_id, actor_id, actor_email, company_id, name, email, phone, role)
                created += 1
            except InputError:
                skipped += 1
        return {'created': created, 'skipped': skipped}

    def export_contacts_csv(self, tenant_id: str) -> str:
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(['id', 'company_id', 'name', 'email', 'phone', 'role_title', 'tags', 'opt_in_channels'])
        for c in self.list_contacts(tenant_id):
            writer.writerow([
                c['id'], c.get('company_id', ''), c.get('name', ''), c.get('email', ''),
                c.get('phone', ''), c.get('role_title', ''), ','.join(c.get('tags', [])), ','.join(c.get('opt_in_channels', [])),
            ])
        return buf.getvalue()
