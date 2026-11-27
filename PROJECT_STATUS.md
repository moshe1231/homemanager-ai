# Estado do projeto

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

Pendências: aceite humano do candidato,
AGENTS protegido (ausente nesta exportação, sem arquivo substituto de instruções), BL-112,
BL-113, LEGAL-01, LAB-01, BL-010/R2-O1 e dependências da SP02 conforme BACKLOG/ROADMAP.
A abertura de nova sessão no Orca é coordenação interna, não requisito de instalação do produto.
Histórico original e relatórios independentes íntegros preservados privadamente; não importá-los.
Não incluir aqui correspondência entre objetos ou localizações identificáveis do registro privado.
