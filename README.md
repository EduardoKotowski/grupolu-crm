# Level Up CRM — Plataforma All-in-One B2B (Reconstrução Completa)

Plataforma SaaS multi-tenant de CRM, automação de marketing, comunicação omnichannel, vendas consultivas B2B, agendamentos, faturamento e relatórios, construída para os clientes do **Grupo Level Up** mantendo integralmente a identidade visual oficial da marca.

## Estrutura de Pastas (Separação em Camadas)

```text
├── wsgi.py                              # Ponto de entrada WSGI para Gunicorn / Render
├── requirements.txt                     # Flask, Gunicorn, psycopg[binary], tzdata
├── clients/mobile/                      # Especificação do cliente móvel iOS/Android
├── tests/unit/                          # Suíte de testes unitários, HTTP e isolamento
└── src/levelup/
    ├── app.py                           # Fábrica Flask, composição e rotas raiz
    ├── schema.sql                       # Esquema PostgreSQL multi-tenant (levelup_v2)
    ├── domain/                          # Modelos de domínio, eventos e validações
    ├── core/                            # Config, i18n (pt-BR/en), auth/2FA, RBAC, store, auditoria
    ├── adapters/                        # Portas de integração e mocks (WhatsApp, Email, Voz, Pagamentos, IA, Social)
    ├── design_system/                   # Tokens CSS, componentes visuais, JS progressivo e shell
    ├── shared/                          # Componentes compartilhados (filtros, estados vazio/erro/permissão)
    ├── api/v1/                          # API REST pública versionada + OpenAPI 3.1 + webhooks
    └── modules/                         # 21 módulos funcionais (§5.1 a §5.21)
        ├── crm/                         # §5.1 Contatos, Empresas B2B, Campos, Smart Lists, CSV, LGPD
        ├── sales/                       # §5.2 Pipelines, Kanban/Lista, Decisores, Round Robin, Previsão
        ├── conversations/               # §5.3 Inbox Omnichannel + WhatsApp Cloud API & Coexistência
        ├── telephony/                   # §5.4 Telefonia, IVR, Gravação, Call Tracking, Power Dialer
        ├── email_marketing/             # §5.5 Campanhas A/B, DNS (SPF/DKIM/DMARC), Métricas
        ├── bulk_messaging/              # §5.6 Disparos SMS/WhatsApp, Opt-out e Trigger Links
        ├── workflows/                   # §5.7 Canvas, Gatilhos, Ações, Simulação, Logs e Export JSON
        ├── sites_funnels/               # §5.8 Funis, Sites, SSL, Pixels, Testes A/B e Blog
        ├── forms/                       # §5.9 Formulários condicionais, Pesquisas, Quizzes e Embed
        ├── scheduling/                  # §5.10 Calendários, Fusos, Buffers, Google/Outlook, Meet/Zoom
        ├── billing/                     # §5.11 Catálogo, Propostas, Contratos, Checkout, Pix/Gateways
        ├── memberships/                 # §5.12 Cursos, Drip, Certificados, Comunidades e Gamificação
        ├── reputation/                  # §5.13 Avaliações Google/Facebook, Funil de Satisfação
        ├── social_planner/              # §5.14 Calendário Editorial, Aprovação e Redes Sociais
        ├── affiliates/                  # §5.15 Afiliados, Links de Indicação e Comissões
        ├── ai/                          # §5.16 Conversation AI, Voice AI, Conteúdo, RAG, Créditos e BYO Key
        ├── reporting/                   # §5.17 Atribuição, Relatórios Agendados e Visão Agência
        ├── agency/                      # §5.18 White Label, Subcontas, Snapshots, SaaS Mode e Rebilling
        ├── mobile/                      # §5.19 Painel Mobile Responsivo & Manifesto PWA
        ├── integrations/                # §5.20 Chaves API por escopo, Webhooks e Conectores Nativos
        └── administration/              # §5.21 Usuários, RBAC, 2FA, Auditoria, LGPD Export/Exclusão
```

## Como Rodar Localmente

```sh
python -m pip install -r requirements.txt
export PYTHONPATH=src
export CRM_SECRET="defina-um-segredo-aleatorio-com-32-ou-mais-caracteres"
export LEVELUP_USE_MEMORY=1   # ou defina DATABASE_URL para PostgreSQL
export CRM_SECURE_COOKIE=0    # apenas para HTTP local
export CRM_BOOTSTRAP_EMAIL="admin@grupolu.com"
export CRM_BOOTSTRAP_PASSWORD="SenhaForteDe14Caracteres!"
flask --app levelup.app:create_app init-db
flask --app levelup.app:create_app run --host 127.0.0.1
```

## Como Rodar em Produção (Render + Neon PostgreSQL)

```sh
export PYTHONPATH=src
export CRM_HOSTS="${RENDER_EXTERNAL_HOSTNAME},localhost,127.0.0.1"
flask --app levelup.app:create_app init-db
exec gunicorn --bind "0.0.0.0:$PORT" --workers 1 --threads 2 wsgi:app
```

## Como Trocar Mocks por APIs Reais ou PostgreSQL

1. **Banco de dados:** remova `LEVELUP_USE_MEMORY=1` e defina `DATABASE_URL`; o `AppConfig` ativa `PostgresStore` automaticamente sobre `levelup_v2`.
2. **Integrações externas (WhatsApp Meta Cloud API, SMTP, Telefonia, Gateways, IA):** implemente as portas definidas em `src/levelup/adapters/ports.py` e passe o `AdapterRegistry` em `create_app({'ADAPTERS': seu_registry})`.

## Como Adicionar um Novo Módulo

1. Crie `src/levelup/modules/<nome>/` com `types.py`, `ports.py`, `repositories.py`, `services.py`, `routes.py` e `templates/<nome>/index.html`.
2. Adicione o identificador em `Module` (`core/access/policy.py`) e em `NAV_SPEC` (`app.py`).
3. Escreva testes unitários e de isolamento em `tests/unit/`.

## Premissas Registradas

- **Stack mantida:** Python 3.11+, Flask 3.1, Jinja2, psycopg e Gunicorn, com CSS centralizado em `tokens.css` e `components.css` e JavaScript progressivo em `app.js`.
- **Emissão fiscal (§3):** NF-e/NFS-e não é emitida nativamente e fica tratada via webhooks/integração opcional.
- **WhatsApp (§5.3):** conexão apenas por Cloud API (Embedded Signup direto/BSP e Coexistência). QR Code não oficial via WhatsApp Web é explicitamente bloqueado.
- **Persistência modular:** entidades dos 21 módulos usam o contrato `TenantStore` (`MemoryStore` em testes e `PostgresStore` em produção no Neon), garantindo isolamento estrito por `tenant_id`.
