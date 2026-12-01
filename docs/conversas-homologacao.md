# Conversas em homologação

O CRM anterior permanece como base; este complemento não substitui a reconstrução de 21 módulos. A simulação fica em `/conversas/`, acessível somente ao membro cujo e-mail corresponde a `CRM_BOOTSTRAP_EMAIL`. Use números e textos fictícios. Não há conexão Meta/BSP nem envio externo.

## Render, Neon e rollback

A entrada `conversation_entry:app` importa `deployment:app` preservando login, sessão, pipeline e cadastros. No início, rode `flask --app conversation_entry init-db`, `flask --app conversation_entry init-submissions` e depois `flask --app conversation_entry init-conversations`. Use a `DATABASE_URL` existente. As tabelas novas `crm_sim_*` são aditivas e vinculadas à subconta. A proteção contra reenvio reutiliza `crm_submissions` com nonce no namespace `simulation:`.

Para desativar sem perder os dados de teste, retorne o comando do Render à entrada `deployment:app` e aos comandos de inicialização anteriores. Não precisa excluir nenhuma tabela.

## Aceite do simulador

Inicie a conexão, avance até ativo, simule entrada, conceda opt-in com evidência fictícia e registre uma resposta. Revogue o opt-in e confirme que um novo envio é recusado. Fora da janela de 24h, o texto livre é recusado; um modelo simulado ainda exige opt-in. Uma mensagem originada no aplicativo Business não abre a janela. A simulação limita a 500 envios por subconta, sem cobrança.
