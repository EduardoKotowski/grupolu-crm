from datetime import datetime, timezone
from uuid import uuid4

from ...core.audit import AuditService
from ...domain.events import DomainEvent, EventBus
from ...domain.models import Money
from ...domain.validation import InputError, clean_cents, clean_text
from ..crm.ports import CRMRepository
from .ports import SalesRepository


class SalesService:
    def __init__(self, repo: SalesRepository, crm_repo: CRMRepository, audit: AuditService, bus: EventBus) -> None:
        self.repo = repo
        self.crm_repo = crm_repo
        self.audit = audit
        self.bus = bus

    def ensure_default_pipeline(self, tenant_id: str) -> dict:
        existing = self.repo.list_pipelines(tenant_id)
        if existing:
            return existing[0]
        pid = 'default-b2b'
        return self.repo.save_pipeline(tenant_id, pid, {
            'name': 'Venda Consultiva B2B',
            'assignees': ['comercial@grupolu.com'],
            'next_assignee_idx': 0,
            'stages': [
                {'id': 'prospeccao', 'name': 'Prospecção', 'probability': 15, 'status': 'aberta'},
                {'id': 'diagnostico', 'name': 'Diagnóstico', 'probability': 35, 'status': 'aberta'},
                {'id': 'proposta', 'name': 'Proposta', 'probability': 60, 'status': 'aberta'},
                {'id': 'negociacao', 'name': 'Negociação', 'probability': 80, 'status': 'aberta'},
                {'id': 'ganha', 'name': 'Ganha', 'probability': 100, 'status': 'ganha'},
                {'id': 'perdida', 'name': 'Perdida', 'probability': 0, 'status': 'perdida'},
                {'id': 'abandonada', 'name': 'Abandonada', 'probability': 0, 'status': 'abandonada'},
            ],
        })

    def create_pipeline(self, tenant_id: str, actor_id: str, actor_email: str, name: str, stages_csv: str, assignees_csv: str = '') -> dict:
        pid = str(uuid4())
        stage_names = [clean_text(s, 60) for s in stages_csv.split(',') if s.strip()]
        if len(stage_names) < 2:
            raise InputError('Informe pelo menos 2 etapas para o pipeline.')
        stages = []
        for idx, sname in enumerate(stage_names):
            prob = min(90, 15 + idx * 20)
            stages.append({'id': f'stg-{idx}-{uuid4().hex[:4]}', 'name': sname, 'probability': prob, 'status': 'aberta'})
        stages.append({'id': f'won-{uuid4().hex[:4]}', 'name': 'Ganha', 'probability': 100, 'status': 'ganha'})
        stages.append({'id': f'lost-{uuid4().hex[:4]}', 'name': 'Perdida', 'probability': 0, 'status': 'perdida'})
        assignees = [clean_text(a, 120) for a in assignees_csv.split(',') if a.strip()]
        pl = self.repo.save_pipeline(tenant_id, pid, {
            'name': clean_text(name, 120),
            'assignees': assignees,
            'next_assignee_idx': 0,
            'stages': stages,
        })
        self.audit.record(tenant_id, actor_id, actor_email, 'sales', 'pipeline.created', pid, pl['name'])
        return pl

    def create_deal(self, tenant_id: str, actor_id: str, actor_email: str, pipeline_id: str,
                    company_id: str, decision_makers: list[str], title: str, amount_raw: str, source: str = '') -> dict:
        pl = self.repo.get_pipeline(tenant_id, pipeline_id) or self.ensure_default_pipeline(tenant_id)
        if not self.crm_repo.get_company(tenant_id, company_id):
            raise LookupError('Empresa não encontrada.')
        valid_contacts = {c['id'] for c in self.crm_repo.list_contacts(tenant_id) if c.get('company_id') == company_id and not c.get('merged_into')}
        for dm in decision_makers:
            if dm not in valid_contacts:
                raise LookupError('Decisor não pertence à empresa selecionada.')
        cents = clean_cents(amount_raw, 'valor da oportunidade')
        first_stage = pl['stages'][0]
        assignees = pl.get('assignees', [])
        owner = ''
        if assignees:
            idx = int(pl.get('next_assignee_idx', 0)) % len(assignees)
            owner = assignees[idx]
            pl['next_assignee_idx'] = (idx + 1) % len(assignees)
            self.repo.save_pipeline(tenant_id, pl['id'], pl)
        did = str(uuid4())
        now = datetime.now(timezone.utc).isoformat()
        deal = self.repo.save_deal(tenant_id, did, {
            'pipeline_id': pl['id'],
            'company_id': company_id,
            'decision_makers': list(dict.fromkeys(decision_makers)),
            'title': clean_text(title, 120, True, 'título'),
            'cents': cents,
            'source': clean_text(source, 80, False) or 'Outbound',
            'stage_id': first_stage['id'],
            'status': first_stage['status'],
            'owner': owner or actor_email,
            'loss_reason': '',
            'stage_entered_at': now,
            'stage_history': [{'stage_id': first_stage['id'], 'entered_at': now, 'seconds_spent': 0}],
            'tasks': [],
        })
        self.audit.record(tenant_id, actor_id, actor_email, 'sales', 'deal.created', did, deal['title'])
        self.bus.publish(DomainEvent(tenant_id, 'sales.deal.created', {'deal_id': did, 'company_id': company_id, 'cents': cents}))
        return deal

    def move_deal(self, tenant_id: str, actor_id: str, actor_email: str, deal_id: str, target_stage_id: str, loss_reason: str = '') -> dict:
        deal = self.repo.get_deal(tenant_id, deal_id)
        if not deal:
            raise LookupError('Oportunidade não encontrada.')
        pl = self.repo.get_pipeline(tenant_id, deal['pipeline_id'])
        if not pl:
            raise LookupError('Pipeline não encontrado.')
        target = next((s for s in pl['stages'] if s['id'] == target_stage_id), None)
        if not target:
            raise InputError('Etapa não pertence a este pipeline.')
        if deal['stage_id'] == target_stage_id:
            return deal
        if target['status'] in ('perdida', 'abandonada') and not loss_reason.strip():
            raise InputError('Informe o motivo de perda ou abandono.')
        now_dt = datetime.now(timezone.utc)
        prev_entered = datetime.fromisoformat(deal['stage_entered_at'])
        spent = max(0, int((now_dt - prev_entered).total_seconds()))
        history = list(deal.get('stage_history', []))
        if history:
            history[-1]['seconds_spent'] = spent
        history.append({'stage_id': target_stage_id, 'entered_at': now_dt.isoformat(), 'seconds_spent': 0})
        deal['stage_id'] = target_stage_id
        deal['status'] = target['status']
        deal['loss_reason'] = clean_text(loss_reason, 300, False) if target['status'] in ('perdida', 'abandonada') else ''
        deal['stage_entered_at'] = now_dt.isoformat()
        deal['stage_history'] = history
        saved = self.repo.save_deal(tenant_id, deal_id, deal)
        self.audit.record(tenant_id, actor_id, actor_email, 'sales', 'deal.moved', deal_id, f"{target['name']}")
        self.bus.publish(DomainEvent(tenant_id, 'sales.deal.moved', {'deal_id': deal_id, 'stage': target['name'], 'status': target['status'], 'company_id': deal['company_id']}))
        return saved

    def add_task(self, tenant_id: str, actor_id: str, actor_email: str, deal_id: str, title: str, due_at: str = '') -> dict:
        deal = self.repo.get_deal(tenant_id, deal_id)
        if not deal:
            raise LookupError('Oportunidade não encontrada.')
        tasks = list(deal.get('tasks', []))
        tasks.append({
            'id': str(uuid4()),
            'title': clean_text(title, 140),
            'due_at': clean_text(due_at, 32, False),
            'done': False,
        })
        deal['tasks'] = tasks
        saved = self.repo.save_deal(tenant_id, deal_id, deal)
        self.audit.record(tenant_id, actor_id, actor_email, 'sales', 'deal.task_added', deal_id, title)
        return saved

    def funnel_metrics(self, tenant_id: str, pipeline_id: str) -> dict:
        pl = self.repo.get_pipeline(tenant_id, pipeline_id) or self.ensure_default_pipeline(tenant_id)
        deals = [d for d in self.repo.list_deals(tenant_id) if d.get('pipeline_id') == pl['id']]
        opened_cents = sum(d['cents'] for d in deals if d['status'] == 'aberta')
        won_cents = sum(d['cents'] for d in deals if d['status'] == 'ganha')
        stage_map = {s['id']: s for s in pl['stages']}
        forecast_cents = sum((d['cents'] * stage_map.get(d['stage_id'], {}).get('probability', 0)) // 100 for d in deals if d['status'] == 'aberta')
        by_stage = []
        for s in pl['stages']:
            s_deals = [d for d in deals if d['stage_id'] == s['id']]
            by_stage.append({
                'stage': s,
                'count': len(s_deals),
                'total_formatted': Money(sum(d['cents'] for d in s_deals)).formatted(),
            })
        return {
            'opened': Money(opened_cents).formatted(),
            'won': Money(won_cents).formatted(),
            'forecast': Money(forecast_cents).formatted(),
            'conversion_pct': round((sum(1 for d in deals if d['status'] == 'ganha') / len(deals)) * 100, 1) if deals else 0.0,
            'by_stage': by_stage,
        }
