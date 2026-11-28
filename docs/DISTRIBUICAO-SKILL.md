# Distribuição da skill nativa: caminhos e alcance da evidência

A unidade de entrega é a pasta `homemanager-ai/` inteira, incluindo `SKILL.md` e [NOTICE.md](../skills/homemanager-ai/NOTICE.md). A [ADR-0016](adr/0016-skill-nativa.md) separa a orientação pelo agente dos cálculos opcionais pela CLI. O aviso acompanha a pasta; não é uma licença aberta.

| Cliente local | Onde o cliente procura a skill pessoal | O que já se observou no projeto (Linux x86_64, `e5f1804`) |
| --- | --- | --- |
| Codex CLI | `$HOME/.agents/skills/homemanager-ai/SKILL.md`. O diretório `.agents/skills` do repositório é outro escopo.[1] | Codex 0.172.0 listou a skill habilitada no **escopo de projeto**: link do diretório no workspace dedicado. Um link só para o arquivo não foi descoberto no primeiro candidato. Não foi um ensaio do caminho pessoal. |
| Claude Code | `~/.claude/skills/homemanager-ai/SKILL.md`. Se `CLAUDE_CONFIG_DIR` estiver definido, a raiz pessoal muda: `$CLAUDE_CONFIG_DIR/skills/homemanager-ai/SKILL.md`.[2][3] | Claude Code 2.1.311 registrou a skill de **projeto** em `.claude/skills` durante a inicialização, sem prompt. Nem a instalação pessoal nem a variante de configuração foram qualificadas por esse ensaio. |
| Hermes local | `$HERMES_HOME/skills/homemanager-ai/SKILL.md` no home efetivo do perfil; o padrão sem perfil alternativo é `~/.hermes/skills/homemanager-ai/SKILL.md`.[4][5] | Hermes 0.21.5+4775.g3ebbaf5 listou e leu o conteúdo no **home dedicado**. O aviso do cliente sobre o destino externo do link foi preservado. Não se ensaiou o perfil em uso pelo integrador. |

**Parecer.** Os três destinos pessoais são documentados. A evidência de [descoberta nativa](COMPATIBILIDADE-V0.md) pertence aos layouts e revisões indicados, não a uma instalação pessoal do novo pacote. No M5, o mantenedor confirmou a CLI e os links de `6876f9a`, não a tarefa de um modelo. No Linux, a inferência posterior do Codex usou a CLI dessa revisão via [app-server e fachada stdio](MCP-LOCAL.md), não o shell/TUI nem a skill sozinha. Para [Claude Code e Hermes](CLIENTES-SECUNDARIOS.md), há contratos offline, não execução da tarefa por modelo. Nada disso estende suporte a apps, clientes em nuvem ou outros sistemas operacionais.

O [instalador da prévia CLI](INSTALL-PREVIEW.md) copiava apenas `SKILL.md` para a geração: seu recibo não atesta que o aviso ou a pasta completa da entrega nativa chegaram ao destino. Para o PR privado, basta declarar o escopo e essa diferença; só uma alegação futura de instalação ou tarefa ponta a ponta exigirá evidência do respectivo pacote, cliente e versão.

## O que se verificou no instalador pessoal

O README fixa o pacote em `6171421beb8a72a3857cd153430535cab1143a70`; o commit da documentação é posterior para não criar uma autorreferência. O SHA-256 do instalador é verificado **antes** de executá-lo. O instalador aceita apenas os cinco caminhos definidos no [manifesto](../distribution/skill-manifest.json), valida os bytes e grava um recibo por destino. Não precisa de gestor de pacotes, conector, CLI do simulador nem conta do fabricante.

No Linux, `tests/test_native_skill_install.py` exercitou instalação, repetição sem mudança de arquivos, atualização entre duas revisões, remoção offline, colisões com conteúdo alheio e falhas de integridade, com transporte GitHub simulado. `tests/test_native_distribution.py` executou as três linhas literais do README com os arquivos reais do pacote, recusou instalador adulterado, reinstalou e removeu em homes temporários. `tests/test_skill_field_report.py` verifica a distinção entre evento ausente e lista vazia e as limitações do relatório. Esses testes não iniciam modelos nem fazem consulta residencial. A CI do PR testa a composição e executa os contratos do instalador em macOS ARM64; consultar o resultado do SHA específico no PR.

## Sources

[1] https://developers.openai.com/codex/skills — Codex — Agent skills
[2] https://code.claude.com/docs/en/skills — Claude Code — Skills
[3] https://code.claude.com/docs/en/claude-directory — Claude Code — The .claude directory
[4] https://hermes-agent.nousresearch.com/docs/user-guide/features/skills — Hermes — Skills System
[5] https://hermes-agent.nousresearch.com/docs/user-guide/profiles — Hermes — Profiles
