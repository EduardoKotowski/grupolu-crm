# Reconstrução do CRM Level Up

A branch `rebuild` é de trabalho. O Render existente continua com a aplicação da `main` e o banco Neon não é alterado por este código. Nenhuma etapa do plano antigo redefine o escopo. O objetivo é substituir a aplicação no mesmo serviço somente após a verificação dos requisitos do documento de escopo, do aceite e da migração dos dados.

## O que existe nesta branch

- `src/levelup/design_system/static/`: tokens e componentes CSS extraídos da identidade publicada. Regressão visual ainda não verificada.
- `src/levelup/core/access/policy.py`: política pura com negação por padrão; separa acesso global, agência e subconta, com concessões específicas para pipeline, calendário e usuário. Não foi ligada a rotas, menus, usuários ou banco.
- `tests/unit/test_rebuild_access.py`: testes unitários da política. Para executá-los em shell POSIX: `PYTHONPATH=src python -m unittest discover -s tests/unit -v`.

## Decisões

- Identidade e propriedade de recursos serão carregadas no servidor; nenhum `tenant_id` vindo do cliente constitui autorização.
- A administração global não concede leitura automática dos dados de clientes. Gestores de agência só administram as agências vinculadas; acessar dados de uma subconta requer vínculo explícito.
- Admin de subconta tem as permissões operacionais da própria conta. Outros papéis precisam de concessão explícita; leitura e escrita são distintas e permissões de módulo não concedem acesso a um pipeline, calendário ou usuário específico.
- Nenhum módulo funcional está concluído na reconstrução. O código legado herdado pela branch e o simulador implantado na `main` não contam como cobertura.
