# HomeManager AI

[Português](README.md) · [Browser operation](skills/homemanager-ai/references/portal.md) · [Notices](skills/homemanager-ai/NOTICE.md)

HomeManager AI v0.1.0: one shared skill for authorized page reading, HomePad programming plans, comparing readings and technical documentation. Uses local Playwright; you sign in yourself. **Real HomeManager programming has not been validated. Automatic writes are disabled in this version, even with `--allow-write`.**

## Install: copy the command for your agent

On the machine that runs the agent, use `sh`, Bash or zsh with `python3` (3.9+), `shasum` and the [GitHub CLI](https://cli.github.com/). If not yet signed in, run `gh auth login --hostname github.com --web` once. While the repository is private, your GitHub account must have access. No clone, `sudo` or manual package installation: the installer creates `~/.homemanager-ai/venv` with Playwright and uses an existing Chromium (or installs one).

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

## First use

1. Open the sign-in page and authenticate:

```sh
python3 -ISB "$HOME/.agents/skills/homemanager-ai/scripts/hm_browser.py" open "https://YOUR-OFFICIAL-ADDRESS" --wait
```

Claude uses `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/homemanager-ai`; Hermes uses `${HERMES_HOME:-$HOME/.hermes}/skills/homemanager-ai`.

2. Start a new agent session and ask:

> Use the homemanager-ai skill to read the report at https://YOUR-OFFICIAL-ADDRESS/REPORT with my already authenticated access. Summarize only the visible keys and actions and state what you could not read. Do not change anything.

3. Name the key, gesture and intended result. The agent prepares the current/intended comparison. Only the integrator saves in the official UI; the skill does not execute that step. The agent can compare authorized before/after readings without claiming it programmed the system.

Rules and commands: [portal.md](skills/homemanager-ai/references/portal.md). Documentation-only survey: [field-guide.md](skills/homemanager-ai/references/field-guide.md).

## Update or uninstall

- **Update:** copy the command from the new revision’s README for the same agent. There is no silent update.
- **Repeat:** the same command verifies files and does not rewrite an intact installation.
- **Remove:** replace `install <agent>` with `uninstall <agent>`. The profile and venv in `~/.homemanager-ai` are kept; delete them yourself if you want.

## Limits

Playwright and Chromium are local dependencies. The interface may change: the agent reads the screen instead of relying on fixed routes. A confirmed save does not prove physical switching, shade travel or dimming. The browser profile holds the authenticated session and must be treated as a credential. Authorized own code and documentation are [MIT](LICENSE.md); dependencies retain their licenses. No manufacturer endorsement. Chromium sandbox is explicitly required, without a disabling fallback. The browser sandbox **does not isolate the session from an agent** with shell access as the same user; this is not an independent approval boundary.
