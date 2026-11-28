# HomeManager AI

[Português](README.md) · [Field guide (Portuguese)](skills/homemanager-ai/references/field-guide.md) · [Compatibility and limits](docs/DISTRIBUICAO-SKILL.md)

Review HomePad programming with your agent. An optional reader captures a visible table from a page the integrator has already opened in their own browser. A local tool compares two captures without retyping the data. **The agent does not sign in, program keys, save face customizations or operate equipment.** The integrator controls access; compatibility with a live HomeManager installation has not been demonstrated. No simulator, background service or VPS is required.

## Install: copy only the command for your agent

On the machine that runs the agent, use your normal account in `sh`, Bash or zsh. You need `python3` (3.9+), `shasum` and the [GitHub CLI](https://cli.github.com/). While the repository is private your GitHub account needs read access; if not yet signed in, run `gh auth login --hostname github.com --web` once. This signs in to **GitHub**, not HomeManager. Never put credentials in an agent prompt. Each command uses this repository’s stable ID, an immutable revision and a SHA-256 check before running the installer. No clone, Python package installation or `sudo` is needed.

### Codex CLI

```sh
(set -eu; r=dcfb3e32bfc1377af6a5e3262e63774960eb95ab; f=$(mktemp); trap 'rm -f "$f"' EXIT; gh api --hostname github.com "repositories/1473915240/contents/scripts/install_skill.py?ref=$r" | python3 -c 'import base64,json,sys;sys.stdout.buffer.write(base64.b64decode(json.load(sys.stdin)["content"]))' >"$f"; printf '%s  %s\n' b7423821fda33d8b37e016609eaba8a5f2f87a4ba28e120cc73f4b4ea2ba55d0 "$f" | shasum -a 256 -c -; python3 -ISB "$f" install codex --ref "$r")
```

### Claude Code

```sh
(set -eu; r=dcfb3e32bfc1377af6a5e3262e63774960eb95ab; f=$(mktemp); trap 'rm -f "$f"' EXIT; gh api --hostname github.com "repositories/1473915240/contents/scripts/install_skill.py?ref=$r" | python3 -c 'import base64,json,sys;sys.stdout.buffer.write(base64.b64decode(json.load(sys.stdin)["content"]))' >"$f"; printf '%s  %s\n' b7423821fda33d8b37e016609eaba8a5f2f87a4ba28e120cc73f4b4ea2ba55d0 "$f" | shasum -a 256 -c -; python3 -ISB "$f" install claude --ref "$r")
```

### Hermes Agent

```sh
(set -eu; r=dcfb3e32bfc1377af6a5e3262e63774960eb95ab; f=$(mktemp); trap 'rm -f "$f"' EXIT; gh api --hostname github.com "repositories/1473915240/contents/scripts/install_skill.py?ref=$r" | python3 -c 'import base64,json,sys;sys.stdout.buffer.write(base64.b64decode(json.load(sys.stdin)["content"]))' >"$f"; printf '%s  %s\n' b7423821fda33d8b37e016609eaba8a5f2f87a4ba28e120cc73f4b4ea2ba55d0 "$f" | shasum -a 256 -c -; python3 -ISB "$f" install hermes --ref "$r")
```

## First task

Start a **new normal session** of your agent and ask:

> Use the homemanager-ai skill. I want to check whether only the selected key’s click action changed. Explain how to obtain two readings of the same report in my authorized interface, what to compare, and what the result cannot prove. Do not sign in or save anything.

Use your own authorized HTTPS portal, sign in outside the agent, and select a single system. The [portal guide](skills/homemanager-ai/references/portal.md) explains how to pin the expected origin and visible identity locally, select a report table and compare two readings. The browser, extension files and downloads must be beyond the agent’s control. The [component comparison](docs/ORIGEM-E-OPERACAO.md) explains which parts of the original are missing and why. The optional [field survey](skills/homemanager-ai/references/field-guide.md) is documentation, not portal access.

## Update or uninstall

- **Repeat:** the same command verifies files without rewriting an intact installation of the same revision.
- **Update:** copy the command from the new approved revision’s README, using the same agent and profile. Do not edit just the revision: the installer checksum is also pinned. There is no silent update from `main`.
- **Remove:** in the command for the installed revision, replace only `install codex` with `uninstall codex`, `install claude` with `uninstall claude`, or `install hermes` with `uninstall hermes`. The command downloads the verified installer; if you retained that verified script, removal itself works offline. It removes only a skill verified against its receipt and hashes. If files were modified or added, or a transaction was interrupted, it stops. Do not force deletion. Keep your own surveys outside the installed directory.

## What gets installed

The [shared skill](skills/homemanager-ai/SKILL.md), guides, local tools, optional browser extension files, sample, [notices](skills/homemanager-ai/NOTICE.md) and a receipt. The installer does not install the extension in a browser or create a session. Codex uses `~/.agents/skills`, Claude uses `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills`, and Hermes uses `${HERMES_HOME:-$HOME/.hermes}/skills`. For a remote Hermes installation, run the command where the intended agent profile runs, not on the chat client. The installer does not edit settings, existing permissions, credentials or third-party skills.

[Evidence by client](docs/DISTRIBUICAO-SKILL.md) · [Optional simulator](docs/QUICK-START.en.md) · [Functional parity](docs/PARIDADE-FUNCIONAL.md) · [Scope decision](docs/adr/0016-skill-nativa.md) · [License status](LICENSE.md). Private evaluation; no open-source license granted and no manufacturer endorsement.
