# ADR-0014 — Aprovação de escrita fora do chat e fora do processo do agente

Status: **Aceita** — decisão expressa do mantenedor na autorização SP01-R1 (2026-11-26).
Substitui a aprovação por TOTP enviado pelo chat da ADR-0006. Gate B aprovado; SP02 não autorizada.

## Contexto

A ADR-0006 previa aprovar planos com `/hm-approve <hash8> <TOTP>` no chat privado com o bot. O comando seria
interceptado antes do LLM pelo hook `pre_gateway_dispatch` do plugin, com falha fechada. Os spikes BL-104/105/106
testaram essa premissa no Hermes 0.21.5 instalado. Os testes rodaram com o `GatewayRunner` real, num contêiner
descartável, sem rede, com `HERMES_HOME` temporário e código sintético (`tests/hermes_contract/`).

1. **Sessão ociosa:** o hook é chamado e o `skip` funciona; o código não chega ao modelo.
2. **Sessão ocupada (`interrupt`, `queue`, `steer`):** o hook **não é chamado**. O comando de plugin também não. O texto
   do `/hm-approve`, com o código, chega ao modelo nos três modos e fica gravado em `state.db` (`messages` e índices
   FTS) e no `agent.log`.
3. **Exceção no hook `pre_gateway_dispatch`:** a mensagem segue o fluxo normal, sem `skip`. O hook falha **aberto**.
4. O hook roda **antes da autorização**: vê remetentes fora da allowlist, mensagens sem remetente e grupos.
5. `pre_tool_call` falha fechado quando um callback lança exceção ou estoura o timeout, inclusive sob YOLO. Mas ele
   **falha aberto** com diretiva malformada e com exceção no próprio despachante. Também não alcança código executado
   pelo terminal do agente com o mesmo UID.

Não existe, no Hermes 0.21.5, um ponto de interceptação que cubra os quatro estados da sessão e falhe fechado. Pela
regra do Gate A, a aprovação por chat fica bloqueada.

## Alternativas

1. Manter o TOTP pelo chat e mudar a configuração do gateway: `busy_input_mode` fixo, ou desativar `steer` e
   `interrupt`. Rejeitada: configuração não é fronteira de segurança, o agente controla a configuração do próprio
   profile e o código já ficaria gravado em `state.db`.
2. Tentar recuperar a aprovação por chat usando novo hook pré-busy ou exceção por gateway: **rejeitada** pelo mantenedor
   na SP01-R1. Não será perseguida no produto atual.
3. **Aprovação fora do chat e fora do processo do agente:** CLI local do broker com fator próprio. O chat só notifica e
   entrega o identificador do plano.
4. Central web de aprovação independente com passkeys (WebAuthn). Evolução futura, não implementada.

## Decisão aceita

Alternativa 3 no MVP; alternativa 4 como evolução.

- **Os gateways (WhatsApp, Telegram, Slack, CLI do Hermes) nunca recebem códigos secretos de aprovação.** Continuam
  disponíveis para consultas, engenharia, preparação de planos, notificações e pedidos de execução de planos já
  aprovados.
- **A aprovação de escrita é feita por `hhm approve <plan_hash>`** num terminal do operador, fora do Hermes. O canal é
  `local_cli`. Requisitos:
  - mostra o resumo canônico do plano a partir do armazenamento do broker, nunca a partir do cliente;
  - exige um **fator de autenticação humana** que o processo do agente não consiga reproduzir: TOTP de um app
    autenticador fora da máquina, digitado em prompt mascarado com eco desligado e lido de um TTY real (stdin
    redirecionado é recusado), ou chave de segurança FIDO2 com presença do usuário;
  - **UID, acesso à CLI/terminal, TTY ou PTY não constituem prova de aprovação humana.** A presença de terminal é
    apenas propriedade da interface, reproduzível pelo agente; a prova vem exclusivamente do fator independente
    validado pelo broker e vinculado ao plano. Testes de PTY sem fator, replay e consumo concorrente são da SP02. O segredo do fator fica no
    armazenamento do broker (usuário do SO separado no modo `isolated`), fora do alcance do UID do agente;
  - vincula a aprovação a operador, identidade, sistema, `plan_hash`, `scope_digest`, snapshot de referência, nível,
    validade, nonce e contador do fator (`ApprovalRecord`, ADR-0005);
  - é consumida atomicamente pela execução. O contador do fator só aceita valores crescentes, o que impede replay.
- **Modo `single_user`** (broker com o mesmo UID do agente): não há aprovação de escrita contra sistema real; a política
  já nega (`REAL_WRITE_NOT_ISOLATED`). Leitura e simulador continuam disponíveis.
- **Extensibilidade:** `ApprovalChannel` (`local_cli`, `chat`, `web`) e `ApprovalFactor` (`totp`, `passkey`) estão no
  modelo. A política só admite o subconjunto qualificado `{local_cli}` (ou conjunto vazio). `chat` é invariavelmente
  negado, mesmo com configuração adulterada; `web` não é qualificado nem habilitável por configuração. Extensibilidade
  exige qualificação, revisão e mudança explícita de código/ADR, não um interruptor que ressuscite canais inseguros.
- **`/hm-approve` não é registrado no plugin real** (SP05). Se o operador digitar algo parecido no chat, a resposta
  orienta a usar `hhm approve`. Nenhum dado vindo do chat cria ou consome aprovação.

## Consequências

- O operador precisa de acesso a um terminal da máquina do broker (local ou SSH) para aprovar escritas. Pelo celular,
  só consulta e acompanhamento, até existir a central web (alternativa 4).
- O núcleo não depende de nenhum hook do Hermes para segurança de escrita. `pre_tool_call` continua como camada
  complementar e o plugin real precisa usar mensagens de bloqueio do tipo string (limitação 5).
- Implementação na SP02: armazenamento do fator no broker, `hhm approve` com prompt em TTY, consumo atômico e contador
  monotônico (BL-206, BL-207).
- Riscos residuais: operador aprova plano ruim (T-05); comprometimento do terminal do operador; root no host (T-25).

## Evidência

`tests/hermes_contract/`, os resultados novos do harness e `tests/hermes_contract/` (marcador `hermes`). Os testes de
limitação falham se o comportamento do Hermes mudar, o que força reavaliar esta ADR.
