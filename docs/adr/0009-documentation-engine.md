# ADR-0009 — Documentation Engine de fonte única; Heditor opcional

Status: **Aceita** — Gate A, 2026-11-26 (D-01) · Criada: 2026-11-25 (SP00)

## Contexto
Relatórios exigem fonte única de dados, testes e separação de marca/textos do código. Ferramentas de mídia
opcionais não devem virar dependência do núcleo. PyMuPDF é AGPL-3.0 ou licença comercial, não dependência obrigatória.

## Alternativas
1. Manter o template de referência como está: marca e textos no código, dependência AGPL obrigatória, sem testes.
2. Tornar a Heditor dependência do núcleo: ela é uma skill de vídeo; usuários sem ela ficariam sem relatório.
3. Geradores de documentos de terceiros (LaTeX, formatos de escritório): mais dependências e menos controle do layout.
4. Modelo documental de fonte única com renderizador HTML padrão e PDF opcional (escolhida).

## Decisão
- Modelo documental versionado, montado só a partir de dados do broker (fonte única).
- Renderizadores plugáveis: **HTML** (padrão, sem dependências pesadas) e **PDF** (extra opcional com Chromium via
  Playwright). Recursos de formulário PDF via biblioteca de licença permissiva quando possível; PyMuPDF só como extra
  opcional e documentado, nunca dependência obrigatória.
- Marca, textos institucionais, idioma e regras editoriais ficam em pacotes de tema e de textos, fora do código.
- Heditor: integração opcional (ex.: QA visual, capas, materiais em vídeo); ausência dela não remove nenhuma função.
- Separação obrigatória nos documentos: "programação digital verificada" × "comissionamento físico realizado".

## Consequências
- Usuários sem Heditor e sem Chromium ainda obtêm relatório em HTML.
- A licença final do projeto precisa ser compatível com os extras opcionais (OPEN-SOURCE §3).
