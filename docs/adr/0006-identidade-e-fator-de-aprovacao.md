# ADR-0006 — Identidade do operador e aprovação fora do LLM

Status: **Substituída parcialmente pela ADR-0014 aceita; estratégia de interceptação de TOTP por chat REJEITADA**
— decisão formal do mantenedor (SP01-R1), 2026-11-26 ·
Criada: 2026-11-25 (SP00)

## Contexto
O gateway do Hermes autentica remetentes por plataforma (allowlist, pairing) e disponibiliza à sessão a plataforma, o
user id e o tipo de chat. Comandos slash de plugin são despachados pelo gateway **antes** do loop do agente, com o
contexto de sessão vinculado (`gateway/run_inbound.py`). Mesmo assim, no mesmo processo, um modelo com ferramentas
indevidas poderia forjar chamadas ao broker com uma identidade falsa. Nome de exibição, número digitado e mensagens
encaminhadas não provam identidade.

## Alternativas
1. Identidade do gateway apenas.
2. Identidade do gateway + botão de confirmação nativo da plataforma (difere por canal).
3. **Identidade do gateway + fator de posse do operador (TOTP, RFC 6238) cadastrado fora do chat**, informado num
   comando slash junto com o hash curto do plano.
4. Aprovação por página web com passkey (WebAuthn).

## Decisão histórica — REJEITADA quanto à aprovação por chat

Conteúdo preservado para rastreabilidade; não constitui instrução de implementação vigente. A ADR-0014 aceita
substitui integralmente a estratégia de interceptação de códigos. UID, TTY e PTY não comprovam fator humano.

Opção 3 era a proposta inicial; opção 4 seria avaliada depois.
- Operador = registro no broker com identidades de plataforma vinculadas pelo administrador.
- Aprovação: `/hm-approve <hash8> <código>` no chat privado com o bot. O comando é tratado pelo plugin antes do LLM, que
  envia ao broker `{platform, user_id, chat_type, hash8, code}`.
- O broker exige: identidade vinculada a um operador ativo; chat privado; concessão do nível do plano; código TOTP
  válido, ainda não usado (contador do último código aceito por operador); hash8 que corresponda a um único plano
  pendente desse operador; plano dentro da validade.
- Na CLI, a identidade é o usuário do SO (via `SO_PEERCRED` no modo `isolated`) e o mesmo TOTP é exigido.
- Mensagens de texto comuns com "autorizo", "aprovo" ou o código fora do comando são ignoradas pelo broker.

## Consequências
- Funciona igual em todos os gateways; nenhuma lógica por canal.
- O código TOTP pode aparecer no histórico da conversa; como é de uso único e vinculado ao contador, não pode ser
  reutilizado. Verificar na SP01 se o texto de comandos de plugin entra no contexto do modelo (BL-106).
- O operador precisa de um app autenticador; cadastro pela CLI do broker (QR ou chave).

## Complemento histórico (Gate A, 2026-11-25) — hipótese refutada em BL-106

Revisão do código do gateway instalado mostrou que comandos slash de plugin só são despachados antes do agente quando
a sessão está **ociosa**. Com o agente ocupado, o texto segue o `busy_input_mode` (interrupt, queue ou steer) e chega
ao modelo. A premissa "tratado pelo plugin antes do LLM" da decisão acima só vale com as mudanças abaixo:

1. **Interceptação primária** por hook `pre_gateway_dispatch` do plugin, que roda uma vez por mensagem recebida, antes
   de autorização, pairing e despacho, em qualquer estado da sessão. O hook reconhece `/hm-approve` (e `/hm_approve`),
   chama o broker, responde pelo adaptador da plataforma e retorna `skip`. Falha fechada: exceções internas retornam
   `skip` com mensagem genérica.
2. O slash command de plugin permanece registrado como **segunda camada**.
3. **CLI do Hermes não aceita TOTP** (a entrada é gravada no histórico local). Aprovação local é feita por
   `hhm approve <hash8>`, fora do Hermes, com prompt mascarado.
4. Os spikes BL-104 e BL-106 confirmam, em `HERMES_HOME` temporário, a identidade disponível no hook e a ausência do
   código no contexto do modelo, no transcript e nos logs, para cada `busy_input_mode`.

Status recomendado: manter **Proposta** até o resultado dos spikes na SP01; aceitar (ou substituir) no Gate B.

## Ressalvas do Gate A

Ressalva A09: decidida após BL-104/BL-106. Diretriz do Gate A: o mecanismo de autenticação e aprovação deve ser extensível (vários métodos de fator e vários canais), a aprovação local pela CLI do broker existe independentemente dos gateways, e o núcleo não pode depender só do hook `pre_gateway_dispatch` nem do TOTP enviado por mensagem. Se a interceptação segura falhar em qualquer estado da sessão, a aprovação por chat permanece bloqueada.

## Resultado de BL-104/BL-106 (SP01, 2026-11-26)

Os spikes, com o `GatewayRunner` real num contêiner isolado (`tests/hermes_contract/`), **refutaram** a premissa
do complemento:

- o hook `pre_gateway_dispatch` só é chamado com a sessão ociosa. Com o agente ocupado (`interrupt`, `queue`, `steer`),
  o texto do `/hm-approve` com o código chega ao modelo e fica gravado em `state.db` e `agent.log`;
- uma exceção no hook não resulta em `skip`: a mensagem segue o fluxo normal (falha aberta).

Consequência: a parte desta ADR que trata da aprovação com TOTP enviado pelo chat é **substituída pela ADR-0014**. Nela,
a aprovação é fora do chat e fora do processo do agente, por `hhm approve` com fator humano. A aprovação por chat fica
bloqueada. Continuam válidos desta ADR:

- o operador como registro no broker, com identidades de plataforma vinculadas pelo administrador;
- a regra de que nome de exibição, número digitado e mensagem encaminhada não provam identidade;
- a regra de que texto livre ("autorizo", "aprovo") é ignorado.

A identidade de gateway serve para consultas e para pedir a execução de um plano **já aprovado**, nunca para aprovar.
