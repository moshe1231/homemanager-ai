# ADR-0012 — Licença candidata Apache-2.0

Status: **Proposta** — mantida no Gate A, 2026-11-26 (D-01) · Criada: 2026-11-25 (SP00)

## Contexto
A especificação indica Apache-2.0 como candidata, sujeita a análise. Dependências observadas: Hermes (MIT), Heditor
(MIT), Playwright (Apache-2.0), Pillow (MIT-CMU), fontTools (MIT), PyMuPDF (AGPL-3.0 ou comercial), fontes Inter,
Geist e JetBrains Mono (OFL-1.1).

## Alternativas
Apache-2.0 (concessão explícita de patentes, compatível com MIT), MIT (mais simples, sem cláusula de patentes),
AGPL-3.0 (forçaria abertura de serviços derivados; afastaria integradores).

## Decisão (proposta)
Apache-2.0 para o código; documentação também sob Apache-2.0 ou CC-BY-4.0 (decidir antes da release); PyMuPDF fora
das dependências obrigatórias; fontes distribuídas com a licença OFL ou baixadas na instalação. Decisão final
condicionada à revisão humana e à posição do fabricante sobre o adaptador (ADR-0007).

## Consequências
Cabeçalho SPDX em cada arquivo de código a partir da SP01; verificação de licenças de dependências no CI.

## Ressalvas do Gate A

BL-112 depende desta decisão.
