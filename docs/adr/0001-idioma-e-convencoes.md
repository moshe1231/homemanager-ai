# ADR-0001 — Idioma e convenções

Status: **Aceita** — Gate A, 2026-11-26 (D-01) · Criada: 2026-11-25 (SP00)

## Contexto
A equipe mantenedora trabalha em português; o produto será publicado para a comunidade do Hermes, majoritariamente
em inglês. Vários agentes (Hermes, Codex, Claude Code, OpenCode) colaboram no repositório.

## Alternativas
1. Tudo em português.
2. Tudo em inglês.
3. Documentação de projeto em português; código, identificadores, mensagens de log e schemas em inglês; README
   público bilíngue antes da release.

## Decisão
Opção 3. ADRs com numeração sequencial de 4 dígitos, status `Proposta`, `Aceita`, `Substituída por ADR-nnnn` ou
`Rejeitada`. Commits com prefixo de escopo. IDs estáveis: `EV-nn` (evidência privada), `BL-nnn` (backlog),
`T-nn` (ameaça), `FR-nn`/`NFR-nn` (requisitos), `TB-n` (fronteira de confiança).

## Consequências
Antes da publicação, `README.md`, `SECURITY.md` e o guia de instalação ganham versão em inglês (BL-807).
