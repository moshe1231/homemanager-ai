# HomeManager AI

[English](README.en.md) · [Operação pelo navegador](skills/homemanager-ai/references/portal.md) · [Avisos](skills/homemanager-ai/NOTICE.md)

Uma skill para o integrador trabalhar no **próprio** sistema HomeManager com o agente que já usa. O agente dirige um Chromium local com Playwright: você faz o login, ele consulta, programa teclas, personaliza HomePads, configura ações e gera documentação — pela interface oficial e com sua autorização.

## Instalar: copie o comando do seu agente

No computador em que o agente roda, use `sh`, Bash ou zsh com `python3` (3.9+), `shasum` e a [CLI do GitHub](https://cli.github.com/). Se ainda não entrou, execute `gh auth login --hostname github.com --web` uma vez. Não há clone, `sudo` nem instalação manual: o instalador cria `~/.homemanager-ai/venv` com Playwright e usa um Chromium já presente (ou instala um).

### Codex CLI

```sh
(set -eu; r=97ad77af339eba9088d740d3ebd009a02034d261; f=$(mktemp); trap 'rm -f "$f"' EXIT; gh api --hostname github.com "repositories/1473915240/contents/scripts/install_skill.py?ref=$r" | python3 -c 'import base64,json,sys;sys.stdout.buffer.write(base64.b64decode(json.load(sys.stdin)["content"]))' >"$f"; printf '%s  %s\n' 386ae99cdd486f0d09c47ddfee6663b9fba0b44af4373e0132203a10573db36b "$f" | shasum -a 256 -c -; python3 -ISB "$f" install codex --ref "$r")
```

### Claude Code

```sh
(set -eu; r=97ad77af339eba9088d740d3ebd009a02034d261; f=$(mktemp); trap 'rm -f "$f"' EXIT; gh api --hostname github.com "repositories/1473915240/contents/scripts/install_skill.py?ref=$r" | python3 -c 'import base64,json,sys;sys.stdout.buffer.write(base64.b64decode(json.load(sys.stdin)["content"]))' >"$f"; printf '%s  %s\n' 386ae99cdd486f0d09c47ddfee6663b9fba0b44af4373e0132203a10573db36b "$f" | shasum -a 256 -c -; python3 -ISB "$f" install claude --ref "$r")
```

### Hermes Agent

```sh
(set -eu; r=97ad77af339eba9088d740d3ebd009a02034d261; f=$(mktemp); trap 'rm -f "$f"' EXIT; gh api --hostname github.com "repositories/1473915240/contents/scripts/install_skill.py?ref=$r" | python3 -c 'import base64,json,sys;sys.stdout.buffer.write(base64.b64decode(json.load(sys.stdin)["content"]))' >"$f"; printf '%s  %s\n' 386ae99cdd486f0d09c47ddfee6663b9fba0b44af4373e0132203a10573db36b "$f" | shasum -a 256 -c -; python3 -ISB "$f" install hermes --ref "$r")
```

## Primeiro uso

1. Abra o login e autentique-se no seu sistema:

```sh
python3 -ISB "$HOME/.agents/skills/homemanager-ai/scripts/hm_browser.py" open "https://SEU-ENDERECO-OFICIAL" --wait
```

Claude usa `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/homemanager-ai`; Hermes usa `${HERMES_HOME:-$HOME/.hermes}/skills/homemanager-ai`.

2. Abra uma nova sessão do agente e peça:

> Use a skill homemanager-ai. Liste os ambientes e módulos do sistema que está aberto, mostre os HomePads e as ações de clique e pressão longa de cada botão. Não altere nada.

3. Para programar, informe a tecla, o gesto e o resultado desejado. O agente mostra o antes e o pretendido, pede sua autorização e só então grava com `--allow-write`; depois relê a tela. Toda escrita fica em `~/.homemanager-ai/browser/audit.log`.

Regras e comandos: [portal.md](skills/homemanager-ai/references/portal.md). Ficha documental sem acesso: [field-guide.md](skills/homemanager-ai/references/field-guide.md).

## Atualizar ou remover

- **Atualizar:** copie o comando do README da nova revisão para o mesmo agente. Não há atualização silenciosa.
- **Repetir:** o mesmo comando confere os arquivos e não reescreve uma instalação íntegra.
- **Remover:** troque `install <agente>` por `uninstall <agente>`. O perfil e o venv em `~/.homemanager-ai` são preservados; apague-os você mesmo se quiser.

## Limites

Playwright e o Chromium são dependências locais. A interface pode mudar: o agente lê a tela em vez de depender de rota fixa. Uma gravação confirmada não prova acionamento físico, curso de cortina ou dimerização. O perfil do navegador contém a sessão autenticada e deve ser tratado como credencial. Sem licença aberta concedida; HomeManager AI é independente e não tem endosso do fabricante.
