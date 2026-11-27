# ADR-0003 — Isolamento: profile dedicado, guarda pre_tool_call e broker com usuário do SO separado

Status: **Aceita** — Gate A, 2026-11-26 (D-01) · Criada: 2026-11-25 (SP00)

## Contexto
A especificação exige que as políticas continuem efetivas em modo YOLO e que o agente não as contorne por terminal,
navegador, APIs, credenciais compartilhadas ou outros toolsets; o isolamento por profile, sozinho, não basta.
Fatos verificados no Hermes 0.21.5:
- profiles separam estado, mas não são sandbox (doc de profiles);
- a proteção de escrita de arquivos não vale para o terminal (doc de segurança);
- YOLO e `approvals.mode: off` ignoram o portão de aprovação humana, inclusive `approve` de plugins e MCP
  `untrusted`; não ignoram bloqueios hardline nem o `block` de `pre_tool_call` (`tools/approval.py`,
  `model_tools.py`);
- plugins rodam no processo com privilégio do agente; capacidades são consentimento, não sandbox;
- um navegador controlado pelo agente não fornece isolamento de credenciais após autenticação.

## Alternativas
1. Confiar no profile dedicado com toolsets mínimos.
2. Profile dedicado + hook `pre_tool_call` que bloqueia ferramentas perigosas.
3. (2) + broker com usuário do SO separado, que guarda credenciais, sessões e política.
4. (3) + contêiner para o Hermes inteiro.

## Decisão
Opção 3, em camadas:
1. **Profile dedicado** `homemanager` com toolsets mínimos: plugin `homemanager`, leitura de arquivos só se
   necessária para anexos, sem `terminal`, `code_execution`, `browser`, `computer_use`, `delegation`, `cronjob` e MCPs
   alheios.
2. **Hook `pre_tool_call` do plugin** que retorna `block` (nunca `approve`) para ferramentas fora de uma allowlist e
   para qualquer acesso a caminhos do broker. `block` vale sob YOLO; falha fechado em timeout.
3. **Broker** como usuário do SO dedicado no modo `isolated`; diretório 0700; socket Unix com verificação de
   `SO_PEERCRED`. O broker recusa escrita em sistemas reais quando não está isolado.
4. Opção 4 fica como recomendação de implantação, não como requisito.

## Consequências
- Mesmo que (1) ou (2) falhem (ex.: o usuário roda o plugin num profile com terminal), o modelo não lê credenciais nem
  sessões, e toda escrita continua exigindo aprovação válida no broker.
- A instalação `isolated` exige criar um usuário do SO; terceiros sem esse privilégio ficam no modo `single-user`,
  sem escrita real. O instalador e a documentação precisam deixar isso claro (BL-208).
- Testes de segurança obrigatórios: YOLO ligado, profile com terminal, chamada direta ao socket (TESTING §5).

## Ressalvas do Gate A

Ressalva A09: a guarda `pre_tool_call` sob YOLO e a identidade da sessão serão qualificadas por BL-105/BL-104. A guarda é defesa complementar; a fronteira principal é o broker com usuário do SO separado, cuja implantação definitiva não ocorre na SP01.
