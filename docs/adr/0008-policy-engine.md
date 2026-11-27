# ADR-0008 — Policy Engine: níveis, classes de efeito e catálogo fechado

Status: **Aceita** — Gate A, 2026-11-26 (D-01) · Criada: 2026-11-25 (SP00)

## Contexto
A especificação define os níveis L0 (consulta), L1 (auditoria, engenharia e planejamento), L2 (programação),
L3 (administração) e L4 (controle físico), com padrão somente leitura, L2 vinculado a plano, L4 desabilitado e sem
herança de L2 para L3 ou L4.

## Alternativas
1. Regras de segurança só na skill ou no prompt: dependem do modelo.
2. Portão de aprovação nativo do Hermes por ferramenta: ignorado sob YOLO e `approvals.mode: off`.
3. Permissões genéricas por ferramenta, sem classes de efeito: não distinguem configurar de acionar.
4. Catálogo fechado com classes de efeito e níveis independentes, decidido no broker (escolhida).

## Decisão
- **Catálogo fechado** de operações. Cada operação tem: id estável, classe de efeito (`READ`, `CONFIG_WRITE`,
  `REGISTRY_WRITE`, `ACTUATE`, `SYSTEM_CRITICAL`, `COMMERCIAL`, `UNKNOWN`), nível mínimo, se exige plano, se é
  reversível, e o adaptador que a implementa. Operação ausente do catálogo = `UNKNOWN` = negada.
- **Níveis**: L1 inclui L0. L2, L3 e L4 são concessões independentes, cada uma exige L1 e **não** implica as outras.
- **Concessões** por operador × sistema × nível, com validade opcional; padrão: nenhuma concessão = nenhum acesso.
  Só o administrador concede, pela CLI do broker; o agente não tem método para isso.
- **L4**: não existe implementação; o catálogo não contém operações `ACTUATE`. Uma futura implementação exige ADR,
  arquitetura de segurança e critérios próprios.
- `SYSTEM_CRITICAL` e `COMMERCIAL` ficam fora do catálogo do produto.
- Decisão de política é uma função pura `(request, operator, grants, plan, approval, mode) -> Allow | Deny(reason)`,
  testada por tabela e propriedades; toda decisão vai para a auditoria.
- A política não muda com YOLO, modo de aprovação do Hermes ou texto do modelo.
- Esclarecimento SP01-R08: `sistema` é o digest da identidade completa confiável (código, origem, login, versão e conta
  do integrador), não só `system_code`. L1 de uma identidade não complementa L2 de outra. A resolução autoritativa
  pertence ao registro do broker (BL-203, SP02); o broker não aceita origem arbitrária informada pelo cliente.
- ADR-0014 aceita: CHAT sempre negado e WEB não qualificado; configurações não ampliam o conjunto qualificado.

## Consequências
- Adicionar capacidade = adicionar entrada ao catálogo + testes + revisão de segurança.
- Classificação inicial em `ARCHITECTURE.md` §1.
