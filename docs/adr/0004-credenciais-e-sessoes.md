# ADR-0004 — Credenciais e sessões no broker (Vault Adapter)

Status: **Aceita em princípio** — Gate A, 2026-11-26 (D-01) · Criada: 2026-11-25 (SP00)

## Contexto
O vault do Hermes cifra senhas, nunca as mostra ao modelo e preenche formulários só na origem exata. Porém ele preenche
páginas **no navegador do agente**; depois do login, a sessão autenticada fica no perfil do navegador que o modelo
controla (CDP, JavaScript arbitrário). Itens locais têm uma única origem; múltiplas origens só em 1Password e
Bitwarden. Backends de vault por plugin existem apenas na documentação mais nova e só para plugins verificados
(ver os contratos do harness). Credenciais compartilhadas são um risco genérico, não uma identidade individual.

## Alternativas
1. Continuar com o vault do Hermes e o navegador do agente.
2. Ler o segredo do vault do Hermes pelo plugin (API não pública) e repassar ao broker.
3. **Store de credenciais próprio do broker**, por operador e origem, com fontes plugáveis (store cifrado local,
   1Password ou Bitwarden por conta de serviço); cadastro por prompt mascarado na CLI do broker.

## Decisão
Opção 3.
- Cadastro (`hhm credential add`) executado pelo humano no terminal do broker; o valor nunca passa pelo Hermes.
- Store cifrado (chave em arquivo 0600 do usuário do broker ou no keyring do SO); metadados visíveis: operador, origem
  exata, identificador, data de validação.
- Validação: login de teste somente leitura; estado `validated`, `invalid`, `expired`, `revoked`.
- Sessões: contexto de navegador e cookies por operador e origem, no diretório do broker; expiração por inatividade
  (padrão 30 min) e absoluta (padrão 8 h); renovação automática por novo login; revogação apaga credenciais e sessões
  do operador e invalida aprovações pendentes.
- Autorização de dispositivo do ADM: o broker detecta a tela, informa o operador e espera; nunca reenvia e-mails em
  laço.
- HTTP sem TLS: o broker recusa enviar credenciais (regra fixa, não configurável pelo agente).

## Consequências
- O operador precisa de acesso ao terminal do broker para cadastrar credenciais (ou de um gerenciador de senhas
  suportado). Onboarding por chat fica fora do MVP.
- O vault do Hermes continua útil para outros sites; o produto não depende dele.
- Limitação de plataforma: se a Home Manager só oferecer credenciais compartilhadas, a identidade individual existe
  apenas no produto (auditoria e aprovação), não na plataforma. Risco residual registrado (THREAT-MODEL T-04).

## Ressalvas do Gate A

Sujeita à qualificação técnica na SP02 (store de credenciais, sessões, rotação, revogação). Nenhum segredo real é usado antes disso.
