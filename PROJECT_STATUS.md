# Estado do projeto

## Candidata v0.1.0 — decisão atual

MIT adotada para código e documentação próprios autorizados; dependências e marcas de terceiros não foram relicenciadas. README e NOTICE acompanham essa decisão. O mantenedor autorizou a publicação da v0.1.0 experimental: merge do PR nº 5, tag, release e repositório público. Instalação pública por `curl`, sem conta no GitHub; detalhes em `docs/RELEASE-v0.1.0.md`.

Playwright é compartilhado pelos três agentes. O sandbox Chromium é exigido explicitamente (`chromium_sandbox=True`), sem desativação por argumento ou variável. Se o host não permitir, a dependência é informada como incompleta, sem mudar o SO. Os arquivos da skill ficam instalados.

**Autorização de escrita:** alterações (`click/fill/select/press`) só rodam em `run` com navegador visível, depois que o integrador clica em "Autorizar alterações" na aba de confirmação que o driver abre, separada da página oficial (clique real `isTrusted`; recusa, fechamento ou 3 minutos sem resposta não alteram nada; aprovação presa à origem exibida; campos de credencial nunca preenchidos). `--allow-write` foi removido. Pedidos, decisões e alterações vão para `audit.log`. A confirmação impede a autoaprovação pela chamada de ferramenta, não isola o perfil de um agente com shell no mesmo usuário. Programação em HomeManager real permanece não validada; as afirmações históricas abaixo não prevalecem sobre esta seção.

## Histórico: uma skill no agente do integrador

A [ADR-0016](docs/adr/0016-skill-nativa.md) fixa a entrega: uma skill pessoal no Codex CLI, Claude Code ou Hermes; simulador, motor e ponte são opcionais. O [README](README.md) é a entrada para instalação, primeira tarefa e remoção. O integrador pode trabalhar a partir de uma ficha de levantamento que esteja autorizado a compartilhar. Isso não conecta o agente à central. O uso operacional da referência original não é uma qualificação da distribuição privada para login, escrita, teste físico ou restauração. Não há solicitação de nova bancada nem homologação manual pelo proprietário.

### Recuperação da capacidade operacional

O PR de distribuição e seu pin de cinco arquivos continuam válidos. A [comparação com a origem](docs/ORIGEM-E-OPERACAO.md) separa o navegador e o cofre do operador, o código de sessão que gravava eventos, a personalização do ADM e os limites da autorização. O incremento do [driver Playwright](skills/homemanager-ai/references/portal.md) permite ao agente operar a interface oficial com login manual do integrador, ler telas e executar passos autorizados; o comparador confere duas leituras sem transcrição. Não é login ou navegação autônomos, não edita a configuração e não qualifica uso contra uma instalação. A antiga decisão de limitar a skill a fichas era uma decisão de escopo; o bloqueio de escrita com sessão sob controle do modelo é independente e permanece. Não há solicitação de teste pessoal ao mantenedor.

Em 2026-11-28, o comando literal do README foi executado com o cliente oficial do GitHub contra o repositório privado, em homes descartáveis: Codex, Claude e Hermes instalaram os 11 arquivos mais o recibo, repetiram sem reescrever e removeram. O helper e o comparador instalados foram exercitados localmente. Um defeito de transporte foi encontrado e corrigido: o tipo de mídia `raw` alterava escapes de controle (`browser/reader.js`, 8803 → 8791 bytes), e o instalador recusou a instalação; a busca passou ao envelope JSON em base64, com teste de corrupção. Não houve login no HomeManager, uso de perfil de navegador real, download em Chromium nem gravação.

A persistência e consumo atômico de aprovação fora do processo do agente possui uma implementação de biblioteca em `src/hermes_homemanager/domain/approval_store.py`, exercitada por `tests/test_approval_store.py`. Ela pertence à SP02 e ao backend isolado; não integra a skill instalada, o simulador nem uma via de escrita de campo.

## Histórico da prévia CP22/CP23

A homologação manual pelo mantenedor foi encerrada. Preservar o candidato CP22/CP23 `6876f9afa338a7aa4388fa1c23c3187097745fb1` e os PRs 1 e 2. O mantenedor confirmou no M5 ARM64 o standalone, wheels locais, CLI, plano, relatório, atualização idempotente, três adaptadores com a mesma skill e CLI sob Seatbelt. A leitura externa não foi contida no ensaio; isso **não** qualifica o isolamento do cliente nem a inferência. Na VPS, o cliente Codex chegou ao executor, mas o namespace interno foi recusado antes do shell; nenhum comando do produto foi executado pelo modelo naquela rodada. Nenhuma dessas limitações reprova o núcleo.

Ordem atual: entregar melhorias da V0 e preparar incrementos sintéticos não bloqueados da V1, sem promovê-la nem expor execução. A sequência de gates da ADR-0015 e a aprovação fora do chat da ADR-0014 permanecem. Instalação comum não requer a infraestrutura de homologação. Consulta/configuração residencial, publicação, mudança de visibilidade, alteração de perfis de produção, merge e alteração de `AGENTS.md` não estão autorizados neste trabalho. As notas abaixo conservam a situação **histórica** de cada gate.

- **Inventário e leitura sintéticos confirmados; sem acesso a sistemas reais.** [Paridade em 24 capacidades](docs/PARIDADE-FUNCIONAL.md), [qualificação separada por agente](docs/COMPATIBILIDADE-V0.md), [incremento de preparação do broker](docs/CONTRATO-BROKER.md), [condições para laboratório e distribuição](docs/LIBERACAO-E-LAB.md).
- Codex realizou consultas à CLI instalada por ferramentas do app-server em ambiente de teste. Não equivale ao funcionamento automático da TUI nem qualifica Claude Code ou Hermes por inferência. O quantitativo de achados e o número de teclas afetadas são grandezas diferentes; o erro da resposta do modelo e os resultados negativos estão preservados.

## Histórico de qualificação

SP01 encerrada. Gate B aprovado pelo mantenedor após terceira revisão independente.
R01 a R10 e N01 encerrados. Critérios 1–6 e 8 PASS; critério 7 PARTIAL aceito sem inspeção adicional.
Python 3.12 e 3.14 qualificados: 520 testes por runtime, incluindo 96 do scanner, mais 23 contratos Hermes (543 casos distintos).
Python 3.11 não qualificado. Código funcional da fundação preservado na exportação.

CP20 — primeiro push privado verificado. Histórico sanitizado independente com dois commits, 119 arquivos, CI remota verde em Python 3.12/3.14 e contratos Hermes qualificados localmente. Não houve publicação aberta.

CP21 — HomeManager AI. O mesmo repositório privado foi renomeado; o HEAD, os commits, a árvore, a execução de CI e as configurações conferidas não mudaram. Sem push novo. Somente o origin do repositório sanitizado mudou. Nome e missão passam a ser independentes de agente; identificadores de pacote, importação, contratos e serviços não foram renomeados. Gate B continua aprovado; a SP02 não foi iniciada.

CP22 — O mantenedor aceitou a [ADR-0015](docs/adr/0015-nucleo-compartilhado-local-first.md), o realinhamento e a implementação privada da V0. Workspace canônico conferido em `docs/realinhamento-local-first`, HEAD de partida `6532fa42f38a03050351670d5163ec01aabf27fd`, 11 alterações esperadas e nenhum outro escritor observado. Git independente; origin de fetch/push e visibilidade privada confirmados. Baseline SP01: núcleo 100% linhas, 315/316 ramos, política 64/64, zero efeitos físicos nos fluxos de programação. Isto não qualifica a V0.

Somente consulta, engenharia de plano, diferenças previstas e relatório sintéticos estão autorizados. Sem autorização de merge, publicação, V1 ou acesso real. PR documental contra main, PR funcional dependente contra a branch documental. Qualificar CLI, instalação e agente separadamente. AGENTS requer interação protegida, nunca arquivo substituto.

Controles CP22: hooks de commit e push, CI por PR, sem proteção obrigatória de main no servidor. A escrita protegida de AGENTS expirou sem consentimento; rascunho preservado fora do Git, sem repetição nem substituto.

Entrega funcional privada: CLI independente, planejador sintético sem escrita, leitura das topologias/personalizações, skill de domínio única, instalador e tutoriais [pt-BR](docs/QUICK-START.md) e [inglês](docs/QUICK-START.en.md). O checkpoint de implementação do código é `453d834`. PR documental nº 1; base do PR funcional: `docs/realinhamento-local-first`. Distinguir ensaio nativo de um agente, comparações da CLI e testes do harness da fundação. A evidência final por SHA pertence aos checks/pareceres do PR funcional.

Revisão técnica do primeiro candidato: corrigidos o limite de confiança dos ancestrais do instalador, lista de arquivos do wheel, fonte offline, recibo inicial, aliases de perfil, descoberta do Codex e tratamento de intenções já conformes ou parcialmente pendentes. A [matriz de qualificação](docs/COMPATIBILIDADE-V0.md) separa descoberta nativa, execução direta e inferência. Por decisão do mantenedor, a demonstração conduzida pelo modelo permanece pendente, sem reutilizar contas existentes. O PR privado nº 2 mantém o gate aberto.

Gate de aceitação V0 — candidato funcional `e5f1804f3e2409ed20b0f80225784ecadd729c23`, PR nº 2 ainda em rascunho. A CLI foi exercitada em Debian limpo sem rede. A descoberta da skill entregue pelo instalador foi confirmada em Codex CLI, Claude Code e Hermes local. A revisão independente das correções não encontrou bloqueadores para consulta e planejamento sintéticos no Linux. A matriz indica exatamente o que cada ensaio comprova; não houve tarefa conduzida por modelo.

Nesse candidato, CI local e hospedada aprovaram Python 3.12 e 3.14; o job hospedado de composição também passou. Por runtime: 699 testes, incluindo os 96 do scanner; mais 23 contratos Hermes na verificação separada, totalizando 722 casos distintos. Cobertura do pacote: 1.662/1.674 linhas e 518/528 ramos. No recorte da fundação: 1.166/1.166 linhas e 315/316 ramos; Policy Engine 64/64 ramos. Sanitização local com os dois dicionários e Gitleaks sobre árvore e histórico sem novos achados. Os logs brutos não são distribuídos. Para retomar, comparar o HEAD do PR com este candidato antes de atribuir resultados, consultar a matriz e o roteiro M5; não iniciar V1.

Pendências: aceite humano do candidato,
AGENTS protegido (ausente nesta exportação, sem arquivo substituto de instruções), BL-112,
BL-113, LEGAL-01, LAB-01, BL-010/R2-O1 e dependências da SP02 conforme BACKLOG/ROADMAP.
A abertura de nova sessão no Orca é coordenação interna, não requisito de instalação do produto.
Histórico original e relatórios independentes íntegros preservados privadamente; não importá-los.
Não incluir aqui correspondência entre objetos ou localizações identificáveis do registro privado.
