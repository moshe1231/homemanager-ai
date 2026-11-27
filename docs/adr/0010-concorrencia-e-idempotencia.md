# ADR-0010 — Concorrência, idempotência e execuções duplicadas

Status: **Aceita em princípio** — Gate A, 2026-11-26 (D-01) · Criada: 2026-11-25 (SP00)

## Contexto
Um lease cooperativo protege apenas participantes que o respeitam. O contrato requer precondição de estado
anterior, idempotência por `JA_CONFORME` e retomada por ledger; persistência e fiscalização definitiva são futuras.

## Alternativas
1. Lease cooperativo por arquivo, como numa skill textual: só protege contra quem o respeita.
2. Lock por sistema sem fencing token: um dono travado com lease expirado ainda poderia gravar.
3. Transação ou versão de objeto na própria plataforma: não existe na interface observada.
4. Lock no broker com fencing token, ledger persistente e precondição por operação (escolhida).

## Decisão
- **Lock por sistema-alvo** no broker, com lease (TTL), dono (approval_id + execution_id) e **fencing token**
  monotônico; toda escrita carrega o token; token antigo é rejeitado.
- **Ledger de execução** persistente por plano: estado de cada operação (`PENDING`, `OK`, `JA_CONFORME`,
  `ISOLADA_ESTADO_DIVERGENTE`, `FALHA_PERSISTENCIA`, `ERRO`). Reexecutar um plano retoma; nunca regrava `OK`.
- **Precondição por operação**: só grava se o estado lido for igual ao anterior esperado do plano.
- **Uma aprovação = uma execução**; uma segunda chamada recebe o status da primeira.
- Alterações concorrentes externas (outra pessoa no app ou no navegador) são detectadas pela precondição e pelo diff
  final; o broker não tenta "vencer" a corrida.

## Semântica do contrato de referência (R03, SP01-R1)

`acquire/check/release` são atômicos em relação uns aos outros na mesma instância, inclusive entre threads.
`check` exige o lease efetivamente ativo com identidade, dono, token e prazo exatamente iguais, além de não vencido.
Liberado/inexistente/divergente/vencido é recusado; token antigo é stale. Reaquisição pelo mesmo dono substitui o lease,
com token maior. `release` não libera o lease de outro dono nem uma substituição. Check não reserva uma escrita futura.
A implementação entregue é só referência em memória/intraprocesso; persistência e fronteira de escrita são BL-208.
Não elimina a janela de alterações diretas na plataforma por terceiros.

## Precedência no simulador de referência (N01, SP01-R2)

Ordem de uma chamada ao simulador: (1) falhas pontuais da chamada são consumidas — `transient` e `interface_changed`
falham; `session_expired` invalida a sessão; `external_change` passa pela validação regular; `lost_response` é apenas
armada; (2) sessão inválida retorna `SESSION_EXPIRED` e descarta a falha armada, sem escrita, histórico ou fencing;
(3) existência do evento, fencing, precondição e validação das ações; (4) mutação do estado, histórico e fencing
juntos; (5) só então a falha armada esconde a resposta. Tipo de falha desconhecido falha fechado. É o contrato do
simulador; a semântica de sessões e retomada do broker real pertence à SP02 (BL-205/BL-208) e à SP03.

## Consequências
- A interface do fabricante não oferece transação; entre a leitura e a gravação existe uma janela. Mitigação:
  releitura imediata e diff final; risco residual documentado (THREAT-MODEL T-10).

## Ressalvas do Gate A

Sujeita à qualificação técnica. Limitação registrada no Gate A: o fencing token só ordena escritores que passam pelo broker; ele **não** controla alterações feitas diretamente na plataforma por terceiros (app, outra pessoa no navegador, outro integrador). Essas alterações só são detectadas pela precondição por operação e pelo diff final.
