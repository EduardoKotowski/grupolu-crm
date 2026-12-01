import hmac
import secrets
from datetime import timedelta
from pathlib import Path

import click
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from jinja2 import ChoiceLoader, FileSystemLoader

from .adapters.mocks import MockAdapters
from .api.v1.routes import bp as api_v1_bp
from .core.access.policy import Action, Module, Resource, allowed
from .core.audit import AuditService
from .core.auth.service import AuthService
from .core.config import AppConfig
from .core.i18n import t as translate
from .core.route_helpers import can_module
from .core.store import MemoryStore, PostgresStore
from .domain.events import EventBus
from .modules.administration.routes import bp as admin_bp
from .modules.administration.services import AdministrationService
from .modules.affiliates.repositories import StoreAffiliatesRepository
from .modules.affiliates.routes import bp as affiliates_bp
from .modules.affiliates.services import AffiliatesService
from .modules.agency.repositories import StoreAgencyRepository
from .modules.agency.routes import bp as agency_bp
from .modules.agency.services import AgencyService
from .modules.ai.repositories import StoreAIRepository
from .modules.ai.routes import bp as ai_bp
from .modules.ai.services import AIService
from .modules.billing.repositories import StoreBillingRepository
from .modules.billing.routes import bp as billing_bp
from .modules.billing.services import BillingService
from .modules.bulk_messaging.repositories import StoreBulkMessagingRepository
from .modules.bulk_messaging.routes import bp as bulk_bp
from .modules.bulk_messaging.services import BulkMessagingService
from .modules.conversations.repositories import StoreConversationsRepository
from .modules.conversations.routes import bp as conversations_bp
from .modules.conversations.services import ConversationsService
from .modules.crm.repositories import StoreCRMRepository
from .modules.crm.routes import bp as crm_bp
from .modules.crm.services import CRMService
from .modules.email_marketing.repositories import StoreEmailMarketingRepository
from .modules.email_marketing.routes import bp as email_bp
from .modules.email_marketing.services import EmailMarketingService
from .modules.forms.repositories import StoreFormsRepository
from .modules.forms.routes import bp as forms_bp
from .modules.forms.services import FormsService
from .modules.integrations.repositories import StoreIntegrationsRepository
from .modules.integrations.routes import bp as integrations_bp
from .modules.integrations.services import IntegrationsService
from .modules.memberships.repositories import StoreMembershipsRepository
from .modules.memberships.routes import bp as memberships_bp
from .modules.memberships.services import MembershipsService
from .modules.mobile.routes import bp as mobile_bp
from .modules.reporting.repositories import StoreReportingRepository
from .modules.reporting.routes import bp as reporting_bp
from .modules.reporting.services import ReportingService
from .modules.reputation.repositories import StoreReputationRepository
from .modules.reputation.routes import bp as reputation_bp
from .modules.reputation.services import ReputationService
from .modules.sales.repositories import StoreSalesRepository
from .modules.sales.routes import bp as sales_bp
from .modules.sales.services import SalesService
from .modules.scheduling.repositories import StoreSchedulingRepository
from .modules.scheduling.routes import bp as scheduling_bp
from .modules.scheduling.services import SchedulingService
from .modules.sites_funnels.repositories import StoreSitesRepository
from .modules.sites_funnels.routes import bp as sites_bp
from .modules.sites_funnels.services import SitesFunnelsService
from .modules.social_planner.repositories import StoreSocialRepository
from .modules.social_planner.routes import bp as social_bp
from .modules.social_planner.services import SocialPlannerService
from .modules.telephony.repositories import StoreTelephonyRepository
from .modules.telephony.routes import bp as telephony_bp
from .modules.telephony.services import TelephonyService
from .modules.workflows.repositories import StoreWorkflowsRepository
from .modules.workflows.routes import bp as workflows_bp
from .modules.workflows.services import WorkflowsService

ROOT = Path(__file__).resolve().parent

NAV_SPEC = (
    (Module.CRM, 'crm', 'nav.crm', 'Comercial & CRM', True),
    (Module.SALES, 'sales', 'nav.sales', '', True),
    (Module.CONVERSATIONS, 'conversations', 'nav.conversations', 'Omnichannel', True),
    (Module.TELEPHONY, 'telephony', 'nav.telephony', '', True),
    (Module.EMAIL_MARKETING, 'email_marketing', 'nav.email_marketing', '', True),
    (Module.BULK_MESSAGING, 'bulk_messaging', 'nav.bulk_messaging', '', True),
    (Module.WORKFLOWS, 'workflows', 'nav.workflows', 'Automação & Captação', True),
    (Module.SITES_FUNNELS, 'sites_funnels', 'nav.sites_funnels', '', True),
    (Module.FORMS, 'forms', 'nav.forms', '', True),
    (Module.SCHEDULING, 'scheduling', 'nav.scheduling', '', True),
    (Module.BILLING, 'billing', 'nav.billing', 'Receita & Experiência', True),
    (Module.MEMBERSHIPS, 'memberships', 'nav.memberships', '', True),
    (Module.REPUTATION, 'reputation', 'nav.reputation', '', True),
    (Module.SOCIAL_PLANNER, 'social_planner', 'nav.social_planner', '', True),
    (Module.AFFILIATES, 'affiliates', 'nav.affiliates', '', True),
    (Module.AI, 'ai', 'nav.ai', 'Inteligência & Gestão', True),
    (Module.REPORTING, 'reporting', 'nav.reporting', '', True),
    (Module.AGENCY, 'agency', 'nav.agency', '', False),
    (Module.MOBILE, 'mobile', 'nav.mobile', '', True),
    (Module.INTEGRATIONS, 'integrations', 'nav.integrations', '', True),
    (Module.ADMINISTRATION, 'administration', 'nav.administration', '', True),
)


def create_app(overrides: dict | None = None) -> Flask:
    cfg = AppConfig.from_env(overrides)
    if not cfg.secret_key or len(cfg.secret_key) < 32:
        raise RuntimeError('Configure CRM_SECRET com pelo menos 32 caracteres.')

    app = Flask(
        __name__,
        static_folder=str(ROOT / 'design_system/static'),
        static_url_path='/design',
        template_folder=str(ROOT / 'design_system/templates'),
    )
    app.config.update(
        SECRET_KEY=cfg.secret_key,
        TRUSTED_HOSTS=cfg.trusted_hosts,
        SESSION_COOKIE_NAME='levelup_crm_v2',
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE='Lax',
        SESSION_COOKIE_SECURE=cfg.secure_cookie,
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
        MAX_CONTENT_LENGTH=128 * 1024,
    )
    app.jinja_loader = ChoiceLoader([
        app.jinja_loader,
        FileSystemLoader(str(ROOT / 'shared/templates')),
    ])

    store = MemoryStore() if cfg.use_memory else PostgresStore(cfg.database_url)
    adapters = (overrides or {}).get('ADAPTERS') or MockAdapters()
    bus = EventBus()
    audit = AuditService(store)
    auth = AuthService(store)

    crm_repo = StoreCRMRepository(store)
    crm_svc = CRMService(crm_repo, audit, bus)
    sales_svc = SalesService(StoreSalesRepository(store), crm_repo, audit, bus)
    conv_svc = ConversationsService(StoreConversationsRepository(store), crm_repo, adapters.whatsapp, audit, bus)
    tel_svc = TelephonyService(StoreTelephonyRepository(store), adapters.telephony, audit, bus)
    email_svc = EmailMarketingService(StoreEmailMarketingRepository(store), adapters.email, audit)
    bulk_svc = BulkMessagingService(StoreBulkMessagingRepository(store), audit, bus)
    wf_svc = WorkflowsService(StoreWorkflowsRepository(store), audit, bus)
    sites_svc = SitesFunnelsService(StoreSitesRepository(store), audit)
    forms_svc = FormsService(StoreFormsRepository(store), crm_svc, audit, bus)
    sched_svc = SchedulingService(StoreSchedulingRepository(store), adapters.calendar, audit, bus)
    bill_svc = BillingService(StoreBillingRepository(store), adapters.payments, audit, bus)
    mem_svc = MembershipsService(StoreMembershipsRepository(store), audit, bus)
    rep_svc = ReputationService(StoreReputationRepository(store), audit, bus)
    soc_svc = SocialPlannerService(StoreSocialRepository(store), adapters.social, audit)
    aff_svc = AffiliatesService(StoreAffiliatesRepository(store), audit)
    ai_svc = AIService(StoreAIRepository(store), adapters.ai, audit)
    reporting_svc = ReportingService(StoreReportingRepository(store), store, audit)
    agency_svc = AgencyService(StoreAgencyRepository(store), store)
    integ_svc = IntegrationsService(StoreIntegrationsRepository(store), audit, bus)
    admin_svc = AdministrationService(store, auth, audit)

    app.extensions['store'] = store
    app.extensions['bus'] = bus
    app.extensions['services'] = {
        'auth': auth,
        'audit': audit,
        'crm': crm_svc,
        'sales': sales_svc,
        'conversations': conv_svc,
        'telephony': tel_svc,
        'email_marketing': email_svc,
        'bulk_messaging': bulk_svc,
        'workflows': wf_svc,
        'sites_funnels': sites_svc,
        'forms': forms_svc,
        'scheduling': sched_svc,
        'billing': bill_svc,
        'memberships': mem_svc,
        'reputation': rep_svc,
        'social_planner': soc_svc,
        'affiliates': aff_svc,
        'ai': ai_svc,
        'reporting': reporting_svc,
        'agency': agency_svc,
        'integrations': integ_svc,
        'administration': admin_svc,
    }

    for bp in (
        crm_bp, sales_bp, conversations_bp, telephony_bp, email_bp, bulk_bp,
        workflows_bp, sites_bp, forms_bp, scheduling_bp, billing_bp, memberships_bp,
        reputation_bp, social_bp, affiliates_bp, ai_bp, reporting_bp, agency_bp,
        mobile_bp, integrations_bp, admin_bp, api_v1_bp,
    ):
        app.register_blueprint(bp)

    @app.template_global()
    def csrf() -> str:
        if 'csrf' not in session:
            session['csrf'] = secrets.token_urlsafe(32)
        return session['csrf']

    @app.template_global()
    def tr(key: str) -> str:
        return translate(key, getattr(g, 'lang', cfg.default_lang))

    @app.before_request
    def before_request():
        g.actor = None
        g.uid = ''
        g.user_email = ''
        g.user_name = ''
        g.user_record = {}
        g.tenant = ''
        g.agency_id = ''
        g.account_name = ''
        g.brand_name = 'Level Up CRM'
        g.brand_group = 'GRUPO LEVEL UP'
        g.brand_mark = 'LU'
        g.tenants = []
        g.nav_items = []
        g.lang = session.get('lang', cfg.default_lang)

        public_endpoints = {'static', 'login', 'healthz', 'forms.public_form', 'mobile.manifest'}
        if request.blueprint == 'api_v1':
            return None

        if request.method == 'POST' and request.endpoint not in public_endpoints:
            sent = request.form.get('csrf', '')
            expected = session.get('csrf', '')
            if not expected or not hmac.compare_digest(sent.encode(), expected.encode()):
                abort(400)

        if request.endpoint in public_endpoints:
            return None

        uid = session.get('uid')
        if not uid:
            return redirect(url_for('login'))

        user = store.get_global('users', uid)
        if not user or not user.get('active', True):
            session.clear()
            return redirect(url_for('login'))

        tenants = auth.available_tenants(user)
        active_tenant = session.get('tenant')
        tenant_obj = next((t for t in tenants if t['id'] == active_tenant), tenants[0] if tenants else None)
        if not tenant_obj or tenant_obj.get('suspended'):
            abort(403)

        g.user_record = user
        g.uid = user['id']
        g.user_email = user['email']
        g.user_name = user.get('name', user['email'])
        g.tenant = tenant_obj['id']
        g.agency_id = tenant_obj.get('agency_id', '')
        g.account_name = tenant_obj['name']
        g.tenants = tenants
        ag = store.get_global('agencies', g.agency_id) if g.agency_id else None
        if ag:
            g.brand_name = ag.get('brand_name', g.brand_name)
            g.brand_mark = ag.get('logo_mark', g.brand_mark)
        g.actor = auth.build_principal(user)

        nav = []
        for mod, bp_name, label_key, group, scoped in NAV_SPEC:
            if can_module(mod, Action.READ, tenant_scoped=scoped):
                nav.append({
                    'bp': bp_name,
                    'href': url_for(f'{bp_name}.index'),
                    'label_key': label_key,
                    'group': group,
                })
        g.nav_items = nav
        return None

    @app.after_request
    def security_headers(response):
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Referrer-Policy'] = 'same-origin'
        response.headers['Content-Security-Policy'] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; "
            "script-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
        )
        return response

    @app.get('/healthz')
    def healthz():
        return {'status': 'ok', 'backend': 'memory' if cfg.use_memory else 'postgres'}

    @app.get('/')
    def overview():
        return render_template('overview.html', rep=reporting_svc.build_report(g.tenant))

    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if request.method == 'POST':
            sent = request.form.get('csrf', '')
            expected = session.get('csrf', '')
            if not expected or not hmac.compare_digest(sent.encode(), expected.encode()):
                abort(400)
            res = auth.authenticate(
                request.form.get('email', ''),
                request.form.get('password', ''),
                request.form.get('otp_code', ''),
            )
            if res and res.get('requires_2fa'):
                flash('Informe o código 2FA da sua conta.', 'error')
                return render_template('login.html')
            if res:
                tenants = auth.available_tenants(res)
                if not tenants:
                    flash('Nenhuma subconta vinculada a este usuário.', 'error')
                    return render_template('login.html')
                session.clear()
                session['uid'] = res['id']
                session['tenant'] = tenants[0]['id']
                session['lang'] = res.get('lang', cfg.default_lang)
                session.permanent = True
                return redirect(url_for('overview'), code=303)
            flash('E-mail, senha ou 2FA inválidos.', 'error')
        return render_template('login.html')

    @app.post('/logout')
    def logout():
        session.clear()
        return redirect(url_for('login'), code=303)

    @app.post('/contexto')
    def switch_context():
        target = request.form.get('tenant_id', '')
        if any(t['id'] == target for t in g.tenants):
            session['tenant'] = target
            flash('Contexto de subconta alterado.', 'success')
        else:
            abort(403)
        return redirect(url_for('overview'), code=303)

    @app.post('/idioma')
    def set_lang():
        lang = request.form.get('lang', 'pt-BR')
        if lang in ('pt-BR', 'en'):
            session['lang'] = lang
        return redirect(request.referrer or url_for('overview'), code=303)

    @app.cli.command('init-db')
    def init_db():
        if isinstance(store, PostgresStore):
            store.init_schema((ROOT / 'schema.sql').read_text(encoding='utf-8'))
        if cfg.bootstrap_email and cfg.bootstrap_password:
            auth.bootstrap_defaults(cfg.bootstrap_email, cfg.bootstrap_password)
        click.echo('Banco e conta inicial Level Up inicializados.')

    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(500)
    def handle_error(exc):
        titles = {
            400: 'Solicitação inválida',
            403: 'Sem permissão para este módulo',
            404: 'Recurso não encontrado',
            500: 'Erro interno ao processar operação',
        }
        return render_template('status.html', title=titles.get(exc.code, 'Erro')), exc.code

    return app
