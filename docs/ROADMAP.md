# Roadmap e gates

## Produto distribuído: skill nativa

A entrega privada é a skill instalada no agente escolhido, com conhecimento compartilhado, exemplos e ferramentas locais. Seu aceite cobre instalação, repetição, atualização, remoção, integridade e o comportamento documentado sobre fichas fornecidas. Não depende de laboratório residencial, inferência dos três modelos, broker ou simulador. Licenciamento e publicação continuam decisões separadas. As condições de consulta e escrita **direta** só se aplicam se essa capacidade for oferecida; um relatório de dados fornecidos não as satisfaz. Ver [ADR-0016](adr/0016-skill-nativa.md).

## Histórico do realinhamento — decisão CP22

Preservar SP00/SP01 e os Gates A/B. A sequência abaixo não muda um gate aprovado; só a V0 está autorizada. Sob a [ADR-0015 aceita](adr/0015-nucleo-compartilhado-local-first.md), separar entregas sintéticas de habilitação real. O detalhamento anterior permanece como referência de rastreabilidade.

1. **Acesso local ao simulador:** antecipar CLI (BL-506), uma skill de domínio (BL-504), instalação/diagnóstico e teste por terceiro (BL-510). Oferecer inventário sintético e relatório básico; não exigir broker privilegiado nem senha. Gate: notebook limpo, tarefa completa e recuperação sem intervenção da equipe.
2. **Planejamento local:** reaproveitar identidade, schemas e política; antecipar BL-306, BL-401–404 e a parte sintética de BL-509. Gate: diff/plano explicáveis, erros de entrada e alvo divergente recusados, sem efeitos físicos.
3. **Qualificação de clientes:** mesma tarefa e saída canônica em Codex CLI, Claude Code e Hermes; Hermes local/VPS são cenários distintos. Qualificar cada par versão/SO e instalação/desinstalação. OpenCode/apps entram à parte; MCP stdio só se necessário. Um preview pode anunciar apenas as células testadas.
4. **Prévia privada por padrão.** V0 planeja sem escrever; V1 só executa e reverte no simulador após qualificação do serviço isolado e da aprovação independente. Nenhuma delas é o MVP-P vigente, que exige MVP-I e Gate R. Propõe-se, para decisão separada, um gate de distribuição pública **somente do simulador**: documentação pt-BR/EN, licença, direitos e uso do nome, segurança, artefatos e autorização humana específica. LAB-01 não é necessário para simular; nenhuma publicação está aprovada.
5. **Consulta real:** sempre por serviço isolado, com credenciais e sessões inacessíveis ao agente, LEGAL-01 + LAB-01 + autorização no alvo. Gate: inventário conferido e zero escrita; escopo não se transfere entre SOs.
6. **Programação autorizada:** ADR-0014, fator independente, ledger/fencing, reversão, releitura, tolerância a falha parcial, paridade e revisão. Só habilitar onde todos os negativos e a homologação passarem.
7. **Evoluções:** gateways, PDF/Heditor, MCP remoto autenticado e capacidades avançadas independentes do primeiro release. Não criar mensageria/agendamento genéricos.

## Marcos e gates

| Marco | Resultado exigido antes de avançar |
| --- | --- |
| V0 — Local Engineering Preview | Consulta, inventário, plano validado, hash/diff e relatório sintéticos; CLI, skill e instalação Linux. Evidência por agente; sem execução. |
| V1 | Execução **sintética** com broker, fator independente, persistência, idempotência, concorrência, falhas e reversão verificadas. |
| V2 | Consulta real com identidade, segredo e sessão isolados; LEGAL-01, LAB-01 e autorização do alvo. Auditoria de zero escrita. |
| V3 | Programação real apenas após qualificar aprovação, precondições, releitura e reversão no laboratório. |
| V4 | Documentação, checklists, atualização e compatibilidade comprovadas. Heditor opcional externo. |
| Release comunitário | Licença, direitos de terceiros e marca, laboratório, revisão de segurança, instalação por terceiro e autorização de distribuição gratuita. |

## Baseline anterior (não é autorização de sprint)

SP01 encerrada; Gate B aprovado com baseline PARTIAL aceita, sem ampliar inspeção.
520 testes por runtime Python 3.12/3.14 (96 do scanner), mais 23 contratos Hermes: 543 casos distintos.
Python 3.11 não qualificado. Nenhuma autorização automática para sprint seguinte.

| Etapa | Escopo | Dependência / gate | Estado histórico (antes de CP20) |
| --- | --- | --- | --- |
| SP00 | Arquitetura e decisões | Gate A | encerrada |
| SP01 | Domínio, política, auditoria, simulador, CI e harness | Gate B | encerrada/aprovada |
| BL-009 | Preparação local de exportação e histórico independente | Autorização de primeiro push separada | sem remoto/origin/push |
| SP02 | Broker, identidades, credenciais, sessões, fator humano, aprovação e persistência | Gate B + autorização expressa | não autorizada |
| SP03 | Conector de leitura, snapshot/diff | Gate C; real depende LEGAL-01/LAB-01 | futura |
| SP04 | Planejamento, execução, reversão e evidências | Gate D; real depende LEGAL-01/LAB-01 | futura |
| SP05 | Plugin, CLI, gateway de teste, documentação mínima | Gate E → Gate F | futura, MVP-S no simulador |
| SP06 | Administração L3, MCP, gateways adicionais | Gate F → Gate G | futura |
| SP07 | Documentação completa, temas, PDF opcional | Gate G → Gate H | futura |
| SP08 | Revisão humana, licença, SBOM, assinatura e release | Gate H → Gate R | futura |

Todos os 78 itens numerados e critérios individuais estão em BACKLOG.md. BL-112 (licença)
permanece transferida para SP02 e não concluída; BL-113 fica futura na SP05. LEGAL-01
bloqueia atividades reais dependentes e distribuição não esclarecida; LAB-01 exige
laboratório específico e nunca cliente. R2-O1/BL-010 é melhoria futura de diagnóstico.

MVP-S é simulador; MVP-I exige integração real autorizada; MVP-P exige Gate R e publicação
expressa. Um GitHub privado não converte nenhum desses estados em autorização open source.
ADRs 0001/2/3/5/8/9/11/13 aceitas; 0004/7/10 aceitas em princípio com qualificação pendente;
0006 substituída parcialmente por 0014 aceita; 0012 continua Proposta. Central web/passkeys
é evolução BL-610, sem implementação autorizada. Nenhuma decisão arquitetural mudou nesta exportação.
