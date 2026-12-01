# CRM Level Up — reconstrução

Código novo independente do legado, com o design system existente. A reconstrução não importa, migra ou apaga os registros de teste da aplicação publicada. O esquema PostgreSQL `levelup_v2` começa vazio. Esta branch não está pronta para substituir o app no Render.

## Desenvolvimento

Python 3.11+ e PostgreSQL. Instale `requirements.txt`. Defina `PYTHONPATH=src`, `LEVELUP_REBUILD_DATABASE_URL` com um banco de desenvolvimento, `CRM_SECRET` com segredo aleatório de 32+ caracteres e `CRM_SECURE_COOKIE=0` exclusivamente para HTTP local. Não coloque segredos no GitHub.

```sh
flask --app levelup.app:create_app init-rebuild
flask --app levelup.app:create_app provision-account
flask --app levelup.app:create_app run --host 127.0.0.1
```

## Estrutura e cobertura

- `src/levelup/design_system/`: identidade visual, shell e estados de erro.
- `src/levelup/core/`: política, login, sessão e identidade da subconta consultada no servidor. A autenticação aceita uma subconta por usuário por enquanto; 2FA, SSO, gestão e seleção de contexto estão pendentes.
- `src/levelup/modules/crm/service.py`: modelos, validação e contrato do repositório. O adapter PostgreSQL está em `postgres.py`; a composição HTTP, em `web.py`. Para trocar o adapter, injete outra implementação do protocolo `Repository` no serviço.
- `src/levelup/schema.sql`: contas, usuários, vínculos, empresas, contatos e auditoria. As novas tabelas não dependem das antigas.
- Para adicionar módulo, crie tipos, regras, repositório, blueprint, templates e testes no diretório do módulo; depois componha em `create_app` e aplique a política de autorização.

§4/§5.21 parciais: política e login básico, sem gestão de agência, fluxo de permissões administrativas, 2FA ou controles completos de privacidade. §5.1 parcial: busca e cadastro de empresas, ficha e contatos vinculados; faltam edição, mesclagem, tags, preferências, listas, campos, histórico, importação e exportação. §§5.2–5.20 não implementados nesta reconstrução. Nenhum critério de aceite do §11 foi validado.
