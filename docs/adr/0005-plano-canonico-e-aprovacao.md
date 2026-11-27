# ADR-0005 — Plano canônico com hash e aprovação vinculada

Status: **Aceita** — Gate A, 2026-11-26 (D-01) · Criada: 2026-11-25 (SP00)

## Contexto
Uma autorização textual livre não prova escopo ou validade. O contrato exige que a autorização identifique operador, sistema,
operações, hash do plano e validade, que mudanças invalidem a aprovação e que "autorizo" não baste.

## Alternativas
1. Autorização textual livre na conversa (como em implementação de referência): não identifica plano, sistema nem validade.
2. Aprovação por operação individual: impraticável para intervenções com dezenas de operações.
3. Assinatura digital do plano com chave do operador (minisign, PGP): forte, mas exige gestão de chaves pelos técnicos;
   reavaliar depois do MVP.
4. Hash do JSON canônico + aprovação consolidada de uso único com fator TOTP (escolhida).

## Decisão
- **Plano** é um documento JSON com schema versionado: alvo (identidade completa do sistema), nível exigido,
  operações (id, entrada, evento, ação anterior esperada, ação pretendida, classe de efeito), exclusões, lotes,
  snapshot de referência (digest), validade solicitada.
- **Canonicalização**: JSON com chaves ordenadas, UTF-8, sem espaços, números normalizados (RFC 8785 JCS ou
  equivalente testado). `plan_hash = sha256(canonical)`. Exibição: hash curto de 8 caracteres hexadecimais e resumo
  humano gerados pelo broker, não pelo modelo.
- **Aprovação**: registro `{approval_id, operator_id, platform_identity, system_id, plan_hash, operations_digest,
  level, issued_at, expires_at (padrão 30 min), nonce, factor: totp}`; uso único; consumida no início da execução.
  Nomes normativos do modelo v1: `identity`, `system_digest`, `scope_digest`, `reference_snapshot_digest`, `channel`,
  `factor_counter`, `status`, `consumed_by`; os nomes indicativos acima não são um segundo schema.
- **Invalidação**: qualquer mudança no plano gera novo hash; aprovações de hash anterior não servem; mudança do
  snapshot de referência (estado do sistema divergiu) exige replanejamento.
- **Revogação**: o operador ou o administrador pode revogar aprovações não consumidas.

## Consequências
- Testes obrigatórios: canonicalização estável, hash diferente para qualquer alteração, aprovação expirada, reuso,
  outro operador, outro sistema (TESTING §5).
- O modelo pode montar planos, mas não pode aprovar nem alterar um plano aprovado sem invalidá-lo.

## Complemento (Gate A, 2026-11-25)

- **Canonicalização restrita:** o schema do plano não usa números de ponto flutuante (percentuais e tempos são
  inteiros), o que elimina a parte mais frágil da RFC 8785. Canonical = UTF-8, chaves ordenadas por unidades de código UTF-16 (não pontos de código Unicode),
  sem espaços, strings com escape mínimo, inteiros em decimal. A implementação é própria, pequena e testada contra
  vetores fixos e propriedades (BL-103).
- **Escopo vinculado na aprovação:** o plano contém o escopo explícito; o registro guarda `scope_digest` (SHA-256 do
  alvo completo, nível, snapshot de referência e entradas de operações), `level`, `system_digest` e
  `reference_snapshot_digest`. Não há um campo `scope` livre duplicado no registro. A política compara esses digests
  ao plano confiável carregado do store do broker (SECURITY §13.6).
- **Aprovação consolidada:** uma aprovação cobre todas as operações do plano; executar um subconjunto (exclusões,
  retomada) é permitido; acrescentar ou alterar operações não (SECURITY §13.7).
- Status recomendado: **Aceitar** no Gate A (aceite já registrado acima).

## Esclarecimento de contrato v1 (SP01-R09)

- Plano e snapshot aceitam somente `schema_version` inteiro estrito `1`: não aceitam versões desconhecidas, booleanos,
  strings ou floats. Os demais contratos são versionados no `$id`/arquivo `.v1.json`; não há versão de payload onde
  o modelo não declara esse campo. Discriminação de versão no RPC externo é obrigação BL-201.
- Hashes/digests são strings de exatamente 64 caracteres hexadecimais minúsculos, sem prefixo; exibição curta nunca
  autoriza nem resolve ambiguidades por si só. `plan_hash` cobre o plano completo. `scope_digest` cobre a visão
  normalizada de escopo; `expected_before` e `intended` são cobertos pelo hash completo.
- Strings não são normalizadas para NFC/NFD. Unicode válido, escapes JSON mínimos, UTF-8 e ordem UTF-16 das chaves
  (inclusive não-BMP) são normativos. Inteiros só no intervalo ±(2^53−1); floats e surrogates isolados são rejeitados.
- Reutiliza-se o serializador restrito existente; não foi criada outra implementação. A pequena implementação
  existente justifica-se por não precisar serializar floats JCS, e é testada por vetores fixos/propriedades.
- Chaves JSON duplicadas devem ser rejeitadas **antes** de virar dicionário no RPC externo (BL-201, SP02) e na
  importação JSON (BL-401, SP04). Dicionários já perderam essa informação: canonicalização não a recupera. Testes de
  integração futuros incluem duplicata no envelope, no plano e em objetos aninhados; nenhuma autorização/efeito.
- Aprovação vigente é a ADR-0014 aceita: fator humano fora do LLM, nunca CHAT.
