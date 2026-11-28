# ADRs — Registros de decisões arquiteturais

Status decididos no Gate A (2026-11-26, decisão D-01 do mantenedor). Cada ADR traz a seção "Ressalvas do Gate A" quando
há condição pendente.

| ADR | Título | Status (Gate A) | Condição / ressalva |
| --- | --- | --- | --- |
| [0001](0001-idioma-e-convencoes.md) | Idioma e convenções | Aceita | — |
| [0002](0002-forma-do-produto.md) | Forma do produto: biblioteca + broker + plugin; MCP e CLI como superfícies | Aceita | — |
| [0003](0003-isolamento-e-guardas.md) | Isolamento: profile dedicado, guarda pre_tool_call, broker com usuário do SO separado | Aceita | A09: qualificar guarda e identidade (BL-104, BL-105) |
| [0004](0004-credenciais-e-sessoes.md) | Credenciais e sessões no broker (Vault Adapter) | Aceita em princípio | Qualificação técnica na SP02 |
| [0005](0005-plano-canonico-e-aprovacao.md) | Plano canônico com hash e aprovação vinculada | Aceita | — |
| [0006](0006-identidade-e-fator-de-aprovacao.md) | Identidade do operador e aprovação fora do LLM | Substituída parcialmente; interceptação por chat rejeitada | A09: BL-104/BL-106 refutaram a interceptação segura; aprovação por chat bloqueada |
| [0007](0007-interface-home-manager.md) | Interface com a Home Manager | Aceita em princípio | LEGAL-01 |
| [0008](0008-policy-engine.md) | Policy Engine: níveis, classes de efeito, catálogo fechado | Aceita | — |
| [0009](0009-documentation-engine.md) | Documentation Engine de fonte única; Heditor opcional | Aceita | — |
| [0010](0010-concorrencia-e-idempotencia.md) | Concorrência, idempotência e execuções duplicadas | Aceita em princípio | Qualificação técnica; fencing não cobre alterações diretas na plataforma |
| [0011](0011-auditoria.md) | Auditoria sanitizada e encadeada | Aceita | Detecção de adulteração, não proteção contra root |
| [0012](0012-licenca-candidata.md) | Licença candidata Apache-2.0 | Proposta | BL-003 / BL-112 |
| [0013](0013-stack-e-ferramentas.md) | Stack e ferramentas de desenvolvimento | Aceita | — |
| [0014](0014-aprovacao-fora-do-chat.md) | Aprovação de escrita fora do chat e do processo do agente | Aceita (decisão SP01-R1) | CHAT indisponível independentemente da configuração; resultado de BL-106; `hhm approve` com fator humano; central web com passkeys como evolução (BL-610) |

[ADR-0015 — Núcleo compartilhado local-first](0015-nucleo-compartilhado-local-first.md): **Aceita no CP22**, substitui parcialmente 0002/0004 e realinha a prioridade de interfaces sem suprimir a fronteira de acesso real da ADR-0014.

[ADR-0016 — Distribuição como skill nativa](0016-skill-nativa.md): a instalação da skill pessoal não exige o simulador, uma central ou infraestrutura própria. Limites de acesso e aprovação de escrita continuam vigentes.

Modelo: Contexto · Alternativas · Decisão · Consequências. Uma ADR aceita só é alterada por outra ADR que a substitua.
