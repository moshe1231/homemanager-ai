# HomeManager AI

[Português](README.md) · [Browser operation](skills/homemanager-ai/references/portal.md) · [Notices](skills/homemanager-ai/NOTICE.md)

One skill for the integrator to work on their **own** HomeManager system with the agent they already use. The agent drives a local Chromium through Playwright: you sign in, it surveys, programs keys, customizes HomePads, configures actions and writes documentation — through the official interface and with your authorization.

## Install: copy the command for your agent

On the machine that runs the agent, use `sh`, Bash or zsh with `python3` (3.9+), `shasum` and the [GitHub CLI](https://cli.github.com/). If not yet signed in, run `gh auth login --hostname github.com --web` once. No clone, `sudo` or manual package installation: the installer creates `~/.homemanager-ai/venv` with Playwright and uses an existing Chromium (or installs one).

### Codex CLI

```sh
(set -eu; r=ae16f978768ce8bdc43e4fb87fea6f74481f93d3; f=$(mktemp); trap 'rm -f "$f"' EXIT; gh api --hostname github.com "repositories/1473915240/contents/scripts/install_skill.py?ref=$r" | python3 -c 'import base64,json,sys;sys.stdout.buffer.write(base64.b64decode(json.load(sys.stdin)["content"]))' >"$f"; printf '%s  %s\n' 4c743d69e3da6db846b7479ee71857d48fe954061577abfdbda89fb1ff34c4b1 "$f" | shasum -a 256 -c -; python3 -ISB "$f" install codex --ref "$r")
```

### Claude Code

```sh
(set -eu; r=ae16f978768ce8bdc43e4fb87fea6f74481f93d3; f=$(mktemp); trap 'rm -f "$f"' EXIT; gh api --hostname github.com "repositories/1473915240/contents/scripts/install_skill.py?ref=$r" | python3 -c 'import base64,json,sys;sys.stdout.buffer.write(base64.b64decode(json.load(sys.stdin)["content"]))' >"$f"; printf '%s  %s\n' 4c743d69e3da6db846b7479ee71857d48fe954061577abfdbda89fb1ff34c4b1 "$f" | shasum -a 256 -c -; python3 -ISB "$f" install claude --ref "$r")
```

### Hermes Agent

```sh
(set -eu; r=ae16f978768ce8bdc43e4fb87fea6f74481f93d3; f=$(mktemp); trap 'rm -f "$f"' EXIT; gh api --hostname github.com "repositories/1473915240/contents/scripts/install_skill.py?ref=$r" | python3 -c 'import base64,json,sys;sys.stdout.buffer.write(base64.b64decode(json.load(sys.stdin)["content"]))' >"$f"; printf '%s  %s\n' 4c743d69e3da6db846b7479ee71857d48fe954061577abfdbda89fb1ff34c4b1 "$f" | shasum -a 256 -c -; python3 -ISB "$f" install hermes --ref "$r")
```

## First use

1. Open the sign-in page and authenticate:

```sh
python3 -ISB "$HOME/.agents/skills/homemanager-ai/scripts/hm_browser.py" open "https://YOUR-OFFICIAL-ADDRESS" --wait
```

Claude uses `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/homemanager-ai`; Hermes uses `${HERMES_HOME:-$HOME/.hermes}/skills/homemanager-ai`.

2. Start a new agent session and ask:

> Use the homemanager-ai skill. List the environments and modules of the open system, show the HomePads and the click and hold actions of each button. Do not change anything.

3. To program, name the key, the gesture and the intended result. The agent shows the current and intended lists, asks for your authorization, then writes with `--allow-write` and reads the screen back. Every write is logged in `~/.homemanager-ai/browser/audit.log`.

Rules and commands: [portal.md](skills/homemanager-ai/references/portal.md). Documentation-only survey: [field-guide.md](skills/homemanager-ai/references/field-guide.md).

## Update or uninstall

- **Update:** copy the command from the new revision’s README for the same agent. There is no silent update.
- **Repeat:** the same command verifies files and does not rewrite an intact installation.
- **Remove:** replace `install <agent>` with `uninstall <agent>`. The profile and venv in `~/.homemanager-ai` are kept; delete them yourself if you want.

## Limits

Playwright and Chromium are local dependencies. The interface may change: the agent reads the screen instead of relying on fixed routes. A confirmed save does not prove physical switching, shade travel or dimming. The browser profile holds the authenticated session and must be treated as a credential. No open-source license granted; HomeManager AI is independent and has no manufacturer endorsement.
