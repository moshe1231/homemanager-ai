# ADR-0011 — Auditoria sanitizada e encadeada

Status: **Aceita** — Gate A, 2026-11-26 (D-01) · Criada: 2026-11-25 (SP00)

## Contexto
O contrato exige auditoria sanitizada com envelope estrito. Logs e documentos não podem
conter credenciais, e dados de clientes não podem vazar para fora do store do operador.

## Alternativas
1. Logs de texto livres por execução, como em implementação de referência: sem campos controlados nem detecção de adulteração.
2. Usar apenas os logs e o banco de sessões do Hermes: ficam no alcance do agente e misturam conteúdo de conversa.
3. Serviço externo de auditoria obrigatório: dependência pesada para instalações pequenas; pode ser destino opcional.
4. Arquivo append-only no broker, encadeado por hash, com campos permitidos e exportação (escolhida).

## Decisão
- Log de auditoria append-only no diretório do broker, um registro JSON por evento: horário, operador, identidade de
  plataforma (sempre digest na SP01-R1), sistema, operação, decisão da política e motivo, correlação do plano/
  aprovação, resultado e digests antes/depois; nunca identificadores externos literais.
- Encadeamento: cada registro contém o sha256 do anterior; verificação por `hhm audit verify`.
- Sanitização na escrita: lista fixa de campos permitidos; valores de credenciais, cookies, tokens e corpos de
  resposta nunca são registrados; nomes de dispositivos e ambientes ficam no store do operador, não no log global.
- Exportação para relatório por plano.

## Contrato de minimização e envelope (R02/R05, SP01-R1)

- `append()` e `verify()` compartilham a validação de todos os campos obrigatórios (`seq`, `ts`, `prev`, `hash`,
  `event`), tipos estritos, limites inteiros seguros, vocabulários e forma canônica. Timestamp negativo ou ausente,
  sequência booleana/fracionária, JSON inválido e falha de canonicalização não legitimam registros. `verify()` devolve
  falha estruturada e `AuditLog` recusa reabrir uma cadeia inválida.
- Eventos atuais: `policy_decision`, `session_start`. Motivos/estados/canais/classes vêm dos enums internos;
  operações vêm do catálogo fechado. Negação de operação desconhecida omite seu texto, em vez de copiá-lo ao log.
- Campos de correlação exigem `AuditDigest(value)`: o digest é calculado sempre com separação de domínio, inclusive
  quando a origem já é hexadecimal. Texto bruto não passa como identificador confiável apenas porque respeita regex.
  A transformação é determinística: consulta e relatório aplicam a mesma transformação ao identificador interno.
- O `plan_hash` no log é a correlação transformada do hash do plano, não o hash original. Não existe conversor para
  declarar um digest externo como confiável. Logs antigos com identificadores literais não são migrados/reabertos.
- Origem: API interna do broker. Identidades são resolvidas no registro confiável (BL-203); enumerações, contagens e
  decisões vêm do estado/código interno. Nunca encaminhar campos arbitrários do cliente para `append()`.
- Digest não autentica origem nem anonimiza entradas de baixa entropia. `verify()` não reconstrói a origem de dados
  já serializados; a fronteira segue sendo o broker isolado, com acesso de arquivo restrito. Diagnósticos não repetem
  nomes de campos desconhecidos ou valores rejeitados. Não é defesa contra código hostil dentro do processo.

## Consequências
- O log não é prova contra um administrador do host com root; é detecção de adulteração para o restante.

## Ressalvas do Gate A

O encadeamento por hash é mecanismo de detecção de adulteração, não proteção contra um operador com root no host.
