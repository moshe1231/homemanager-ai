# Arquitetura

ADR-0002: biblioteca núcleo, broker isolado e clientes finos (plugin Hermes, CLI e MCP).
O broker com usuário próprio do SO será a fronteira principal; hooks são complementares.
A SP01 implementa só a biblioteca, simulador e testes; o restante continua planejado.

## Implementado e qualificado

- `domain/`: modelos tipados, JSON Schema e hashes canônicos; v1 estrita em plano/snapshot.
- `policy/`: catálogo fechado e níveis independentes; concessão vinculada ao digest da
  identidade completa. CHAT sempre negado, WEB não habilitável por configuração.
- `audit/`: envelope estrito, vocabulários fechados e correlações por digest calculado.
  Encadeamento detecta adulteração parcial; sem âncora externa não prova integridade absoluta.
- `connector/`: Protocol e simulador; sem rede nem acesso à plataforma.
- lease de referência: atômico na mesma instância, não persistente nem multiprocesso.

## Planejado, não implementado

SP02: socket Unix, registro autoritativo de operadores/alvos, credenciais separadas do agente,
sessões, fator humano validado pelo broker, aprovação vinculada ao plano de uso único e
consumo atômico, locks/fencing e ledger persistentes. `dev` e `single-user` não autorizam
escrita real; `isolated` depende da qualificação e de autorização explícita.
SP03: conector de leitura; SP04: planner/executor/reversão; SP05: superfícies e documentação.
Nenhuma destas etapas foi iniciada automaticamente pelo Gate B.

## Precedência no simulador

Falhas imediatas são consumidas em ordem; perda de resposta fica apenas armada. Sessão
inválida impede escrita. Existência, fencing, precondição e ações são validados antes da
mutação conjunta de snapshot/histórico/fencing. Só então a resposta pode ser perdida.
Detalhes normativos e ressalvas: ADR-0010. Semântica definitiva de sessões é futura.
