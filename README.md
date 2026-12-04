# HomeManager AI

[English](README.en.md) · [Operação pelo navegador](skills/homemanager-ai/references/portal.md) · [Avisos](skills/homemanager-ai/NOTICE.md)

HomeManager AI v0.1.0: uma skill compartilhada para consultar telas autorizadas, preparar a programação de HomePads, comparar leituras e gerar documentação. Usa Playwright local; você faz o login. **Programação em HomeManager real ainda não validada. A gravação automática está bloqueada nesta versão, inclusive com `--allow-write`.**

## Instalar: copie o comando do seu agente

No computador em que o agente roda, use `sh`, Bash ou zsh com `python3` (3.9+), `shasum` e a [CLI do GitHub](https://cli.github.com/). Se ainda não entrou, execute `gh auth login --hostname github.com --web` uma vez. Enquanto o repositório estiver privado, sua conta GitHub precisa ter acesso. Não há clone, `sudo` nem instalação manual: o instalador cria `~/.homemanager-ai/venv` com Playwright e usa um Chromium já presente (ou instala um).

### Codex CLI

```sh
(set -eu; r=d2cd18952e0ca3df8178cf13705e71e28322b925; f=$(mktemp); trap 'rm -f "$f"' EXIT; gh api --hostname github.com "repositories/1473915240/contents/scripts/install_skill.py?ref=$r" | python3 -c 'import base64,json,sys;sys.stdout.buffer.write(base64.b64decode(json.load(sys.stdin)["content"]))' >"$f"; printf '%s  %s\n' 9a57ecca6206ac9cc02a351bff4f90f6e0ae8c95cc7b58c9e3ffa2f9cda22807 "$f" | shasum -a 256 -c -; python3 -ISB "$f" install codex --ref "$r")
```

### Claude Code

```sh
(set -eu; r=d2cd18952e0ca3df8178cf13705e71e28322b925; f=$(mktemp); trap 'rm -f "$f"' EXIT; gh api --hostname github.com "repositories/1473915240/contents/scripts/install_skill.py?ref=$r" | python3 -c 'import base64,json,sys;sys.stdout.buffer.write(base64.b64decode(json.load(sys.stdin)["content"]))' >"$f"; printf '%s  %s\n' 9a57ecca6206ac9cc02a351bff4f90f6e0ae8c95cc7b58c9e3ffa2f9cda22807 "$f" | shasum -a 256 -c -; python3 -ISB "$f" install claude --ref "$r")
```

### Hermes Agent

```sh
(set -eu; r=d2cd18952e0ca3df8178cf13705e71e28322b925; f=$(mktemp); trap 'rm -f "$f"' EXIT; gh api --hostname github.com "repositories/1473915240/contents/scripts/install_skill.py?ref=$r" | python3 -c 'import base64,json,sys;sys.stdout.buffer.write(base64.b64decode(json.load(sys.stdin)["content"]))' >"$f"; printf '%s  %s\n' 9a57ecca6206ac9cc02a351bff4f90f6e0ae8c95cc7b58c9e3ffa2f9cda22807 "$f" | shasum -a 256 -c -; python3 -ISB "$f" install hermes --ref "$r")
```

## Primeiro uso

1. Abra o login e autentique-se no seu sistema:

```sh
python3 -ISB "$HOME/.agents/skills/homemanager-ai/scripts/hm_browser.py" open "https://SEU-ENDERECO-OFICIAL" --wait
```

Claude usa `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/homemanager-ai`; Hermes usa `${HERMES_HOME:-$HOME/.hermes}/skills/homemanager-ai`.

2. Abra uma nova sessão do agente e peça:

> Use a skill homemanager-ai para ler o relatório em https://SEU-ENDERECO-OFICIAL/RELATORIO, com meu acesso já autenticado. Resuma somente as teclas e ações visíveis e indique o que não conseguiu consultar. Não altere nada.

3. Informe a tecla, o gesto e a intenção. O agente prepara o antes/pretendido e a conferência. Somente o integrador salva na interface oficial; a skill não executa essa etapa. O agente pode comparar leituras autorizadas antes/depois, sem declarar que programou o sistema.

Regras e comandos: [portal.md](skills/homemanager-ai/references/portal.md). Ficha documental sem acesso: [field-guide.md](skills/homemanager-ai/references/field-guide.md).

## Atualizar ou remover

- **Atualizar:** copie o comando do README da nova revisão para o mesmo agente. Não há atualização silenciosa.
- **Repetir:** o mesmo comando confere os arquivos e não reescreve uma instalação íntegra.
- **Remover:** troque `install <agente>` por `uninstall <agente>`. O perfil e o venv em `~/.homemanager-ai` são preservados; apague-os você mesmo se quiser.

## Limites

Playwright e o Chromium são dependências locais. A interface pode mudar: o agente lê a tela em vez de depender de rota fixa. Uma gravação confirmada não prova acionamento físico, curso de cortina ou dimerização. O perfil do navegador contém a sessão autenticada e deve ser tratado como credencial. Código e documentação próprios autorizados sob [MIT](LICENSE.md); terceiros mantêm suas licenças. Sem endosso do fabricante. O sandbox Chromium é exigido explicitamente, sem fallback que o desative. O sandbox do navegador **não isola a sessão do agente** que tem shell sob o mesmo usuário; não use esse modelo como garantia de autorização independente.
