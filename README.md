# HomeManager AI

[English](README.en.md) · [Guia de campo](skills/homemanager-ai/references/field-guide.md) · [Capacidades e limites](docs/DISTRIBUICAO-SKILL.md)

Use o agente que você já tem para levantar HomePads, comparar a programação registrada com a desejada e documentar o que deve permanecer igual. A skill analisa uma ficha autorizada do seu sistema ou um exemplo fictício. **Ela não entra na central, não programa teclas e não aciona dispositivos.** O simulador é opcional. Não há conta do projeto, assinatura, serviço de fundo ou VPS obrigatória.

## Instalar: copie apenas o comando do seu agente

No computador em que roda o agente, use sua conta normal e um terminal `sh`, Bash ou zsh. É preciso ter `python3` (3.9+), `shasum` e a [CLI do GitHub](https://cli.github.com/). Como o repositório é privado, sua conta GitHub precisa de acesso de leitura; se ainda não entrou, execute `gh auth login --hostname github.com --web` uma vez. Isso autentica **no GitHub**, não no HomeManager. Nunca cole credenciais em um pedido ao agente. Os comandos usam o identificador estável deste repositório, uma revisão fixa e SHA-256 antes de executar o instalador. Não é preciso clonar, instalar pacotes Python nem usar `sudo`.

### Codex CLI

```sh
(set -eu; r=6171421beb8a72a3857cd153430535cab1143a70; f=$(mktemp); trap 'rm -f "$f"' EXIT; gh api --hostname github.com -H "Accept: application/vnd.github.raw+json" "repositories/1473915240/contents/scripts/install_skill.py?ref=$r" >"$f"; printf '%s  %s\n' cbef92a8d9f07ce2ced98b809dfd153a365b3e1b3a7313658d0c0d6efac0980e "$f" | shasum -a 256 -c -; python3 -ISB "$f" install codex --ref "$r")
```

### Claude Code

```sh
(set -eu; r=6171421beb8a72a3857cd153430535cab1143a70; f=$(mktemp); trap 'rm -f "$f"' EXIT; gh api --hostname github.com -H "Accept: application/vnd.github.raw+json" "repositories/1473915240/contents/scripts/install_skill.py?ref=$r" >"$f"; printf '%s  %s\n' cbef92a8d9f07ce2ced98b809dfd153a365b3e1b3a7313658d0c0d6efac0980e "$f" | shasum -a 256 -c -; python3 -ISB "$f" install claude --ref "$r")
```

### Hermes Agent

```sh
(set -eu; r=6171421beb8a72a3857cd153430535cab1143a70; f=$(mktemp); trap 'rm -f "$f"' EXIT; gh api --hostname github.com -H "Accept: application/vnd.github.raw+json" "repositories/1473915240/contents/scripts/install_skill.py?ref=$r" >"$f"; printf '%s  %s\n' cbef92a8d9f07ce2ced98b809dfd153a365b3e1b3a7313658d0c0d6efac0980e "$f" | shasum -a 256 -c -; python3 -ISB "$f" install hermes --ref "$r")
```

## Primeira tarefa

Abra uma **nova sessão normal** do seu agente e peça:

> Use a skill homemanager-ai e a ficha de exemplo instalada. Liste os HomePads; para cada botão, separe clique e pressão longa. Mostre o que ficaria preservado, o que mudaria e o que precisa de confirmação. Não execute alterações.

Para seu projeto: «Oriente o levantamento de um ambiente pela interface que já utilizo» ou «Com este resumo autorizado, compare as ações atuais e pretendidas de iluminação e cortina e gere uma tabela de entrega». O [guia](skills/homemanager-ai/references/field-guide.md) explica como registrar observações. O [analisador local](skills/homemanager-ai/scripts/field_report.py) também funciona sem modelo: não envie fichas, backups ou identificadores privados a um provedor. Leia a saída localmente e compartilhe apenas o trecho aprovado. Uma proposta não é uma gravação; verificá-la na instalação exige uma nova leitura independente.

## Atualizar ou desinstalar

- **Repetir:** o mesmo comando confere os arquivos e não reescreve uma instalação íntegra da mesma revisão.
- **Atualizar:** copie o comando do README da nova revisão aprovada para o mesmo agente e perfil. Não altere apenas o SHA: a soma do instalador também está fixada. Não há atualização silenciosa a partir de `main`.
- **Remover:** use o comando da revisão instalada e troque apenas `install codex` por `uninstall codex`, `install claude` por `uninstall claude` ou `install hermes` por `uninstall hermes`. A linha baixa o instalador verificado; se já tiver essa cópia local verificada, a remoção em si funciona offline. O instalador só retira a pasta da skill que reconhece pelo recibo e pelos hashes. Se houver arquivos alterados, estranhos ou transação interrompida, ele para. Não apague a pasta à força. Guarde fichas de trabalho fora dela.

## O que é instalado e o que não é

Apenas a [skill](skills/homemanager-ai/SKILL.md), o guia, [um exemplo](skills/homemanager-ai/examples/survey.csv), o analisador e os [avisos](skills/homemanager-ai/NOTICE.md), mais um recibo local. Codex usa `~/.agents/skills`, Claude usa `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills` e Hermes usa `${HERMES_HOME:-$HOME/.hermes}/skills`. Para Hermes em outro computador, o comando pertence ao ambiente do perfil que executa o agente, não ao terminal do cliente de chat. Não edita configurações, permissões existentes, credenciais nem skills de terceiros.

[Compatibilidade por cliente](docs/DISTRIBUICAO-SKILL.md) · [Simulador opcional](docs/QUICK-START.md) · [Paridade funcional](docs/PARIDADE-FUNCIONAL.md) · [Decisão de escopo](docs/adr/0016-skill-nativa.md) · [Licença e avisos](LICENSE.md). Avaliação privada; sem licença aberta concedida e sem endosso do fabricante.
