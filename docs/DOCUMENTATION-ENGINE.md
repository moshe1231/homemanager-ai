# DOCUMENTATION-ENGINE — Relatórios técnicos e documentação As Built

> SP01 encerrada/Gate B aprovado; SP02 não autorizada. Apenas núcleo/simulador/CI/harness implementados.
> Broker, sistemas reais, executor e superfícies de produto continuam planejados. LEGAL-01/LAB-01/BL-112 abertas.

Decisão em ADR-0009. Modelo e renderização planejados, sem templates ou marcas corporativas.

## 1. Objetivos

- Gerar documentos a partir de **dados estruturados do broker**, com uma única fonte de informação.
- Nunca confundir **programação digital verificada** (releitura da configuração) com **comissionamento físico
  realizado** (teste presencial).
- Funcionar sem a Heditor e, no modo mínimo, sem navegador.
- Separar conteúdo, marca, textos institucionais e idioma.

## 2. Documentos

| Documento | Conteúdo | Fonte | Prioridade |
| --- | --- | --- | --- |
| Relatório técnico de programação | Identificação, arquitetura do sistema, mapas de módulos, fichas de HomePads, matriz lógica, rastreabilidade, pendências, limitações, controle de revisão | Snapshot, inventário, matrizes, plano, ledger | MVP |
| Fichas de HomePads | Imagem do teclado (quando houver), botões numerados e coloridos por estado, entradas, Clique/Segura | Customização, topologia, matriz | MVP |
| Mapas de entradas e saídas | Por módulo: entrada → teclados → ação; saída → dispositivo → carga | Inventário, matriz | MVP |
| Matrizes física e lógica | Tabelas paginadas | Matrizes | MVP |
| Gestão de pendências | ID, ambiente, teclado, entrada, problema, função atual e pretendida, ação, responsável **sugerido**, prioridade **proposta**, status, prazo, evidência | Status de entrada, decisões | MVP |
| Diagrama de arquitetura | Módulos, gateways, integrações IR/TCP | Inventário | Pós-MVP |
| Caderno de comissionamento | Por ambiente e grupo em paralelo: configuração gravada × função esperada, campos de validação (identificação, entrada, clique, segura, paralelos, dispositivo), verificações por equipamento (persiana: sentido, parada, curso; ar; TV), termo de encerramento; nada pré-marcado | Matrizes, dispositivos | Pós-MVP |
| As Built | Relatório consolidado após comissionamento, com resultados de campo importados | Caderno preenchido + estado final | Pós-MVP |
| Manual de utilização | Linguagem simples, só funções gravadas ou mantidas; demais como "em definição"; marca d'água "preliminar" até o comissionamento | Matriz | Pós-MVP |

## 3. Arquitetura

```
dados do broker ─► DocumentModel (schema versionado, validado)
                       │
                       ├─► tema (cores, logos, fontes)        ┐ pacotes separados,
                       ├─► textos (institucionais, idioma)     ┘ fora do código
                       ▼
                 builders (relatório, fichas, caderno, manual)
                       ▼
            renderizador HTML (padrão)  ──►  renderizador PDF (extra opcional: Chromium/Playwright)
                                                   └─► pós-processo: sumário com páginas reais, marcadores,
                                                       links internos, campos de formulário
                       ▼
            validador: links, alvos do sumário, overflow, imagens ausentes, placeholders literais,
                       dados sensíveis, campos pré-preenchidos, contagens contra o DocumentModel
```

- O `DocumentModel` é gerado por código do produto, não por adaptadores escritos à mão por projeto.
- Textos variáveis do projeto ficam no modelo, nunca no template.
- A legenda de estados é fixa e documentada: gravado e verificado, mantido, pendente, temporário, conflito/aciona
  outro ambiente, fora da topologia, sem teclado e sem ação.

## 4. Heditor e alternativas

| Situação do usuário | Resultado |
| --- | --- |
| Sem Heditor, sem Chromium | HTML autocontido (imprimível pelo navegador do usuário) |
| Sem Heditor, com extra PDF instalado | PDF com sumário, marcadores, links e campos |
| Com Heditor | Igual ao anterior; a Heditor pode ser usada para QA visual (folhas de contato), capas e materiais em vídeo, como passo opcional |

A Heditor não é chamada pelo núcleo; uma integração opcional pode ler os artefatos gerados.

## 5. Dependências e licenças

| Dependência | Uso | Licença | Decisão |
| --- | --- | --- | --- |
| Jinja2 ou templates próprios | HTML | BSD | Núcleo |
| Playwright + Chromium | PDF | Apache-2.0 / BSD | Extra `pdf` |
| PyMuPDF | Campos AcroForm e marcadores | AGPL-3.0 ou comercial | Evitar no extra padrão; avaliar alternativa permissiva (ex.: pypdf para marcadores e campos) na SP07 (BL-704) |
| Fontes Inter, Geist, JetBrains Mono | Tipografia opcional | OFL-1.1 | Distribuir com licença ou baixar na instalação |

## 6. Regras editoriais genéricas

Tamanhos de fonte definidos pelo tema e testados por legibilidade; conteúdo flui entre páginas; tabelas divididas por linha com
cabeçalho repetido; plantas em página inteira em paisagem com marcadores clicáveis; imagens de equipamentos só oficiais
e com fonte citada; bornes só pela serigrafia visível; "carga não identificada" para saídas sem nome; "sem ação
cadastrada" em vez de "livre"; função pretendida separada da configuração gravada; responsável e prazo só com
confirmação.

## 7. Testes

Geração a partir de modelos sintéticos; testes de snapshot do HTML; validação de PDF (quando o extra estiver
presente); verificação de contagens e de ausência de dados sensíveis; verificação de que nenhum documento declara teste
físico sem resultado importado (TESTING §7).
