# HomeManager AI

[Português](README.md) · [Field guide (Portuguese)](skills/homemanager-ai/references/field-guide.md) · [Compatibility and limits](docs/DISTRIBUICAO-SKILL.md)

Use your existing agent to survey HomePads, compare documented programming with the intended behavior, and record what should stay unchanged. The skill works from an authorized survey of your system or a fictional example. **It does not sign in to a controller, program keys or operate devices.** The simulator is optional. No project account, subscription, background service or VPS is required.

## Install: copy only the command for your agent

On the machine that runs the agent, use your normal account in `sh`, Bash or zsh. You need `python3` (3.9+), `shasum` and the [GitHub CLI](https://cli.github.com/). While the repository is private your GitHub account needs read access; if not yet signed in, run `gh auth login --hostname github.com --web` once. This signs in to **GitHub**, not HomeManager. Never put credentials in an agent prompt. Each command uses this repository’s stable ID, an immutable revision and a SHA-256 check before running the installer. No clone, Python package installation or `sudo` is needed.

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

## First task

Start a **new normal session** of your agent and ask:

> Use the homemanager-ai skill and its bundled survey. List the HomePads, distinguishing click from hold for each button. Show what stays unchanged, what would change, and what needs confirmation. Do not apply anything.

For your own project: “Guide me through a survey of one room using my usual interface” or “Using this authorized summary, compare current and intended lighting and shade actions and prepare a handover table.” The [field guide](skills/homemanager-ai/references/field-guide.md) explains how to record observations. The [local analyzer](skills/homemanager-ai/scripts/field_report.py) also works without a model. Do not send private surveys, backups or identifiers to a model provider; review results locally and share only the approved portion. A proposal is not an applied change; verification against the installation requires an independent readback.

## Update or uninstall

- **Repeat:** the same command verifies files without rewriting an intact installation of the same revision.
- **Update:** copy the command from the new approved revision’s README, using the same agent and profile. Do not edit just the revision: the installer checksum is also pinned. There is no silent update from `main`.
- **Remove:** in the command for the installed revision, replace only `install codex` with `uninstall codex`, `install claude` with `uninstall claude`, or `install hermes` with `uninstall hermes`. The command downloads the verified installer; if you retained that verified script, removal itself works offline. It removes only a skill verified against its receipt and hashes. If files were modified or added, or a transaction was interrupted, it stops. Do not force deletion. Keep your own surveys outside the installed directory.

## What gets installed

Only the [shared skill](skills/homemanager-ai/SKILL.md), guide, [sample](skills/homemanager-ai/examples/survey.csv), analyzer and [notices](skills/homemanager-ai/NOTICE.md), plus a local receipt. Codex uses `~/.agents/skills`, Claude uses `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills`, and Hermes uses `${HERMES_HOME:-$HOME/.hermes}/skills`. For a remote Hermes installation, run the command where the intended agent profile runs, not on the chat client. The installer does not edit settings, existing permissions, credentials or third-party skills.

[Evidence by client](docs/DISTRIBUICAO-SKILL.md) · [Optional simulator](docs/QUICK-START.en.md) · [Functional parity](docs/PARIDADE-FUNCIONAL.md) · [Scope decision](docs/adr/0016-skill-nativa.md) · [License status](LICENSE.md). Private evaluation; no open-source license granted and no manufacturer endorsement.
