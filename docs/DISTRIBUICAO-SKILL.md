# Distribuição da skill nativa: caminhos e alcance da evidência

A unidade de entrega é a pasta `homemanager-ai/` inteira, incluindo `SKILL.md` e [NOTICE.md](../skills/homemanager-ai/NOTICE.md). A [ADR-0016](adr/0016-skill-nativa.md) separa a orientação pelo agente dos cálculos opcionais pela CLI. O aviso acompanha a pasta com o texto MIT para o código e documentação próprios autorizados; não licencia terceiros.

| Cliente local | Onde o cliente procura a skill pessoal | O que já se observou no projeto (Linux x86_64, `e5f1804`) |
| --- | --- | --- |
| Codex CLI | `$HOME/.agents/skills/homemanager-ai/SKILL.md`. O diretório `.agents/skills` do repositório é outro escopo.[1] | Codex 0.172.0 listou a skill habilitada no **escopo de projeto**: link do diretório no workspace dedicado. Um link só para o arquivo não foi descoberto no primeiro candidato. Não foi um ensaio do caminho pessoal. |
| Claude Code | `~/.claude/skills/homemanager-ai/SKILL.md`. Se `CLAUDE_CONFIG_DIR` estiver definido, a raiz pessoal muda: `$CLAUDE_CONFIG_DIR/skills/homemanager-ai/SKILL.md`.[2][3] | Claude Code 2.1.311 registrou a skill de **projeto** em `.claude/skills` durante a inicialização, sem prompt. Nem a instalação pessoal nem a variante de configuração foram qualificadas por esse ensaio. |
| Hermes local | `$HERMES_HOME/skills/homemanager-ai/SKILL.md` no home efetivo do perfil; o padrão sem perfil alternativo é `~/.hermes/skills/homemanager-ai/SKILL.md`.[4][5] | Hermes 0.21.5+4775.g3ebbaf5 listou e leu o conteúdo no **home dedicado**. O aviso do cliente sobre o destino externo do link foi preservado. Não se ensaiou o perfil em uso pelo integrador. |

**Parecer.** Os três destinos pessoais são documentados. A evidência de [descoberta nativa](COMPATIBILIDADE-V0.md) pertence aos layouts e revisões indicados, não a uma instalação pessoal do novo pacote. No M5, o mantenedor confirmou a CLI e os links de `6876f9a`, não a tarefa de um modelo. No Linux, a inferência posterior do Codex usou a CLI dessa revisão via [app-server e fachada stdio](MCP-LOCAL.md), não o shell/TUI nem a skill sozinha. Para [Claude Code e Hermes](CLIENTES-SECUNDARIOS.md), há contratos offline, não execução da tarefa por modelo. Nada disso estende suporte a apps, clientes em nuvem ou outros sistemas operacionais.

O [instalador da prévia CLI](INSTALL-PREVIEW.md) copiava apenas `SKILL.md` para a geração: seu recibo não atesta que o aviso ou a pasta completa da entrega nativa chegaram ao destino. Para o PR privado, basta declarar o escopo e essa diferença; só uma alegação futura de instalação ou tarefa ponta a ponta exigirá evidência do respectivo pacote, cliente e versão.

## v0.1.0 — alcance atual

Os comandos do README fixam a revisão do pacote com SHA-256 do instalador e manifesto fechado de oito arquivos, baixados por `curl` somente em HTTPS a partir do repositório público, sem conta no GitHub (a busca por envelope base64 da API do `gh`, descrita abaixo, pertence às revisões privadas). A licença MIT acompanha a instalação em `NOTICE.md`. O sandbox Chromium é exigido explicitamente. Alterações só rodam após o clique do integrador em "Autorizar alterações" no navegador e ficam em `audit.log`; isso evita autoaprovação pela chamada de ferramenta, mas não isola uma sessão de um agente sob o mesmo usuário. Programação em HomeManager real não validada; instalação nos destinos não é inferência operacional.

## Histórico: revisão anterior

O pacote atual está fixado em `dcfb3e32bfc1377af6a5e3262e63774960eb95ab`. O [driver de navegador](../skills/homemanager-ai/references/portal.md) e o comparador pertencem à mesma skill. O instalador prepara `~/.homemanager-ai/venv` com Playwright, localiza um Chromium e atualiza os layouts anteriores (5 e 11 arquivos) apenas se o recibo, a árvore inteira e os hashes forem válidos. O agente opera a interface oficial; a sessão é criada por login manual do integrador e as alterações exigem a confirmação do integrador no navegador e ficam registradas em `audit.log`. O [inventário de reaproveitamento](ORIGEM-E-OPERACAO.md) indica onde terminava a pasta original e onde começava o código do piloto.

## Verificações da revisão inicial do instalador pessoal

No PR original, o README fixava o pacote em `6171421beb8a72a3857cd153430535cab1143a70`; o commit da documentação é posterior para não criar uma autorreferência. O SHA-256 do instalador é verificado **antes** de executá-lo. Aquela versão aceitava apenas os cinco caminhos do manifesto, validava os bytes e gravava um recibo por destino. A revisão seguinte mantém a verificação da lista fechada e inclui os arquivos do leitor no [manifesto atual](../distribution/skill-manifest.json). A linha do README e o instalador buscam os arquivos pelo envelope JSON em base64 da API oficial, byte a byte; o tipo de mídia `raw` não era confiável para os arquivos com escapes de controle. O instalador também cria o venv do Playwright e valida a abertura do navegador; `HOMEMANAGER_AI_SKIP_BROWSER=1` pula essa etapa. Não precisa de gestor de pacotes, conector, CLI do simulador nem conta do fabricante.

No Linux, `tests/test_native_skill_install.py` exercitou instalação, repetição sem mudança de arquivos, atualização entre duas revisões, remoção offline, colisões com conteúdo alheio e falhas de integridade, com transporte GitHub simulado. `tests/test_native_distribution.py` executou as três linhas literais do README com os arquivos reais do pacote, recusou instalador adulterado, reinstalou e removeu em homes temporários. `tests/test_skill_field_report.py` verifica a distinção entre evento ausente e lista vazia e as limitações do relatório. Esses testes não iniciam modelos nem fazem consulta residencial. A CI do PR testa a composição e executa os contratos do instalador em macOS ARM64; consultar o resultado do SHA específico no PR.

## Evidência específica do leitor

O teste Node usa objetos DOM/Chromium sintéticos para chamar o código da extensão. No contrato entre linguagens, os bytes do Blob produzido pelo popup chegam sem transcrição ao `inventory` e ao `compare` Python; reutilizar a mesma captura é recusado. Isso não equivale a renderização pelo Chromium: a tentativa headless neste host parou em `No usable sandbox!` e nenhuma proteção foi desativada. Não há evidência de download em navegador real, de compatibilidade das telas HomeWeb/ADM, de login por agente ou de gravação. Não há tarefa de homologação para o mantenedor.

## Sources

[1] https://developers.openai.com/codex/skills — Codex — Agent skills
[2] https://code.claude.com/docs/en/skills — Claude Code — Skills
[3] https://code.claude.com/docs/en/claude-directory — Claude Code — The .claude directory
[4] https://hermes-agent.nousresearch.com/docs/user-guide/features/skills — Hermes — Skills System
[5] https://hermes-agent.nousresearch.com/docs/user-guide/profiles — Hermes — Profiles
