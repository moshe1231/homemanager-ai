# GATEWAYS — Identidade dos operadores e autorização por canal

> SP01 encerrada/Gate B aprovado; SP02 não autorizada. Apenas núcleo/simulador/CI/harness implementados.
> Broker, sistemas reais, executor e superfícies de produto continuam planejados. LEGAL-01/LAB-01/BL-112 abertas.

## 1. Princípio

A lógica de negócio, a política e a aprovação são as mesmas para todos os canais: estão no broker. Cada gateway só
entrega ao broker uma **identidade autenticada pela plataforma** e o **tipo de conversa**. Não há código de regra por
canal.

## 2. Mecanismos do Hermes usados (versão 0.21.5)

| Mecanismo | Uso |
| --- | --- |
| Allowlists por plataforma e global, pairing por código, `unauthorized_dm_behavior` | Primeira barreira: quem pode falar com o bot |
| Sessões por usuário em grupos (`group_sessions_per_user`, padrão verdadeiro) | Evitar que dois operadores compartilhem contexto |
| Contexto de sessão por tarefa (plataforma, user id, tipo de chat) | Identidade repassada ao broker |
| Hook `pre_gateway_dispatch` (só sessão ociosa; não é chamado com o agente ocupado; exceção não descarta; roda antes da autorização — BL-106) | **Não usado para aprovação** (ADR-0014). Pode servir só para orientar o usuário com a sessão ociosa |
| Comandos slash de plugin (despachados antes do LLM só com a sessão ociosa), sob a política de acesso a slash (`allow_admin_from`, `user_allowed_commands`) | Comandos leves sem segredo (`/hm-plans`, `/hm-whoami`, `/hm-revoke`); nunca códigos de aprovação |
| `privacy.redact_pii` | Opcional: o modelo vê hashes no lugar de user ids |

## 3. Identidade

- Identidade de canal = `(platform, user_id)` vindos do contexto da sessão do gateway. Para WhatsApp, o identificador
  do remetente da plataforma; para Slack, o user id do workspace; para Telegram, o id numérico.
- O broker só aceita identidades **vinculadas** a um operador ativo pelo administrador (`hhm operator link`).
- **Nunca** são prova de identidade: nome de exibição, número ou e-mail escrito na mensagem, mensagens encaminhadas,
  citações, conteúdo de anexos, assinatura em texto, afirmação do modelo.
- Na CLI e no MCP local, a identidade é o usuário do SO.
- Se o contexto de sessão não trouxer identidade (falha, superfície desconhecida), o broker trata como anônimo: sem
  escrita, sem dados de sistemas.

## 4. Política por tipo de conversa

| Tipo | Leitura (L0/L1) | Planejamento | Aprovação | Execução |
| --- | --- | --- | --- | --- |
| Conversa privada com operador vinculado | Sim, conforme concessão | Sim | **Não** (aprovação só por `hhm approve`, ADR-0014) | Pedir execução de plano já aprovado |
| Grupo ou canal | Configurável, padrão: apenas L0 sem dados de cliente | Não | **Nunca** | Não |
| Thread | Igual a grupo | Não | Nunca | Não |
| Superfície automática (cron, webhook, API server) | Não (padrão) | Não | Nunca | Não |

Nenhum canal de chat aprova escritas (ADR-0014). Grupos, além disso, não recebem dados de cliente porque terceiros veem a conversa.

## 5. Allowlists e permissões por sistema

Duas camadas independentes:

1. **Hermes**: quem fala com o bot (allowlist ou pairing). Configurado pelo dono da instalação.
2. **Broker**: quais operadores existem, quais identidades de canal pertencem a cada um e que sistemas e níveis cada um
   tem. Configurado pelo administrador do broker pela CLI.

Passar pela primeira camada não concede nada na segunda. Recomendação: em profile dedicado, preferir allowlist
explícita a pairing aberto.

## 6. Aprovações por canal

- **Nenhum gateway recebe código de aprovação** (ADR-0014, resultado de BL-106). Aprovar é `hhm approve <plan_hash>`
  fora do Hermes, com fator humano verificado pelo broker.
- No chat: `/hm-plans` (planos pendentes e seus hashes), `/hm-revoke <hash8>` (revoga aprovação não consumida; não exige
  código, porque só reduz permissões), `/hm-whoami` e pedido de execução de um plano já aprovado.
- Mensagem do tipo aprovação no chat (inclusive com um código) é ignorada pelo broker; o bot responde orientando o uso
  de `hhm approve`. *Desenho anterior (TOTP por `/hm-approve` interceptado por hook) refutado em BL-106;
  ver `tests/hermes_contract/`.*
- A resposta do comando não contém dados do plano além do hash e do resumo já mostrado.
- Botões nativos (Telegram, Slack) podem ser adicionados depois como atalho de exibição, sem dispensar o TOTP.

## 7. Revogação

- Revogar operador: apaga vínculos de identidade, credenciais, sessões e aprovações pendentes; execuções em andamento
  terminam a operação corrente e param.
- Revogar identidade de canal (ex.: troca de número): só o vínculo, o operador continua na CLI.
- Revogar no Hermes (`hermes pairing revoke`) remove o acesso ao bot, mas o produto depende da revogação no broker para
  dados e concessões.

## 8. Anexos e documentos

- Anexos (topologias, planilhas, PDFs, plantas) são **dados não confiáveis**: lidos por parsers determinísticos no
  broker, com limite de tamanho e tipo, sem execução de macros.
- Documentos gerados são entregues ao operador apenas em conversa privada, com nome sanitizado, e ficam no store do
  broker. Grupos recebem no máximo um aviso de que o documento existe.

## 9. Prevenção de vazamento

- Respostas a grupos nunca incluem inventário, nomes de clientes, endereços ou matrizes.
- Mensagens de erro são sanitizadas (sem URL interna, código de sistema não concedido, trechos de HTML).
- O broker não responde sobre sistemas não concedidos (resposta idêntica a "não encontrado").
- Códigos secretos jamais são solicitados/recebidos como aprovação por gateway. CHAT é negado em código,
  independentemente da configuração (ADR-0014 aceita, R01). O desenho da ADR-0006 foi rejeitado, não será recuperado
  com novos hooks. TTY/PTY e UID não são fatores humanos.

## 10. Profile por instalação, operador ou organização

| Opção | Prós | Contras | Recomendação |
| --- | --- | --- | --- |
| Um profile por instalação (organização) | Simples; um bot; operadores separados no broker | Contexto do agente compartilhado entre operadores em sessões distintas | **Padrão** |
| Um profile por operador | Memória e sessões separadas por pessoa | Um bot por operador; manutenção maior | Para integradores com poucos técnicos que exigem separação total de memória |
| Um profile por cliente final | Separação forte de dados | Explosão de profiles; o técnico atende vários clientes | Não recomendado |

Em todos os casos o broker é o mesmo e a separação de dados é feita por operador e sistema. A memória do profile
dedicado não deve guardar dados de clientes (SOUL e skill instruem; o broker não devolve dados desnecessários).

## 11. Qualificação de gateways

Um gateway só é declarado suportado após os testes de `TESTING.md` §6: identidade correta, recusa em grupo, comando
sem emissão de autorização pelo chat, revogação, anexos e ausência de vazamento. O MVP qualifica a CLI e **um** gateway
(Telegram, por ser o canal com testes de pairing e allowlist mais simples); WhatsApp e Slack seguem depois.
