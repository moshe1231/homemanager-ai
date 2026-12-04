# HomeManager AI

[Português](README.md)

HomeManager AI is a free, open-source skill for integrators who work with HomeManager. With it you ask your AI agent — **Codex CLI**, **Claude Code** or **Hermes Agent** — in plain language to survey, program, customize, diagnose and document **your** system through the official interface. The work happens in a browser on your computer, with **your** login, and no change is made unless you authorize it in the browser.

> **Version 0.1.0, experimental.** Installation and change confirmation have been tested. Programming on real HomeManager systems **has not been validated** in this version: always check the result in the system and on site. See [What has been validated](#what-has-been-validated).

## What the skill does

- **Survey:** reads the system's screens and reports and summarizes rooms, modules, devices, HomePads, keys and events.
- **Program:** prepares and applies key programming (click, long press) through the official editors.
- **Customize:** adjusts key functions, names and icons.
- **Diagnose:** looks for programming conflicts, shared inputs and keys with no function.
- **Document:** produces technical tables of HomePads, keys, rooms, functions and events.
- **Verify:** compares the reading before with the reading after and reports what changed and what was preserved.

## Before you start (once)

1. **A computer with a screen:** macOS or Linux with a desktop. Servers and VPS without a screen usually cannot open the protected browser (see [If the browser does not open](#if-the-browser-does-not-open)). Windows is not supported in this version.
2. **One of the agents installed and signed in:** [Codex CLI](https://github.com/openai/codex), [Claude Code](https://docs.anthropic.com/en/docs/claude-code/overview) or [Hermes Agent](https://hermes-agent.nousresearch.com/docs).
3. **Python 3.10 or newer:**
   - **macOS:** download and install it from [python.org/downloads](https://www.python.org/downloads/). `curl` already ships with macOS.
   - **Ubuntu/Debian:** open the Terminal and run:

```sh
sudo apt update && sudo apt install -y curl python3 python3-venv
```

   To check the version, run `python3 --version`.
4. **Internet access** to download the skill and the browser (about 200 MB the first time).

You do not need a GitHub account, a copy of the repository or any Python setup.

## 1. Install

Open the Terminal, copy the command for your agent, paste it and press Enter. You can repeat the same command as often as you like: it checks the files and never duplicates anything.

### Codex CLI

```sh
(set -eu; r=874603324a37ba5f7b96180b6d84db9697493e66; f=$(mktemp); trap 'rm -f "$f"' EXIT; curl -fsSL --proto =https --proto-redir =https -o "$f" "https://raw.githubusercontent.com/moshe1231/homemanager-ai/$r/scripts/install_skill.py"; printf '%s  %s\n' 98fc686adfd54d722cad7779f63534636e17c8eb44903c969ca005736a178cd1 "$f" | shasum -a 256 -c -; python3 -ISB "$f" install codex --ref "$r")
```

### Claude Code

```sh
(set -eu; r=874603324a37ba5f7b96180b6d84db9697493e66; f=$(mktemp); trap 'rm -f "$f"' EXIT; curl -fsSL --proto =https --proto-redir =https -o "$f" "https://raw.githubusercontent.com/moshe1231/homemanager-ai/$r/scripts/install_skill.py"; printf '%s  %s\n' 98fc686adfd54d722cad7779f63534636e17c8eb44903c969ca005736a178cd1 "$f" | shasum -a 256 -c -; python3 -ISB "$f" install claude --ref "$r")
```

### Hermes Agent

```sh
(set -eu; r=874603324a37ba5f7b96180b6d84db9697493e66; f=$(mktemp); trap 'rm -f "$f"' EXIT; curl -fsSL --proto =https --proto-redir =https -o "$f" "https://raw.githubusercontent.com/moshe1231/homemanager-ai/$r/scripts/install_skill.py"; printf '%s  %s\n' 98fc686adfd54d722cad7779f63534636e17c8eb44903c969ca005736a178cd1 "$f" | shasum -a 256 -c -; python3 -ISB "$f" install hermes --ref "$r")
```

The command downloads exactly this version, checks the installer's fingerprint (SHA-256) before running it and checks every file of the skill. It then places the skill in the agent's folder and prepares the browser in `~/.homemanager-ai`. At the end it prints:

- `installed: ...` or `unchanged: ...` — the skill is installed.
- `browser ready: ...` — the browser is ready. Go to step 2.
- `browser setup incomplete: ...` — the skill is installed, but the browser did not open. See [If the browser does not open](#if-the-browser-does-not-open).

## 2. Sign in to HomeManager (once)

Run the command for your agent:

**Codex CLI**

```sh
python3 -ISB "$HOME/.agents/skills/homemanager-ai/scripts/hm_browser.py" open --wait
```

**Claude Code**

```sh
python3 -ISB "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/homemanager-ai/scripts/hm_browser.py" open --wait
```

**Hermes Agent**

```sh
python3 -ISB "${HERMES_HOME:-$HOME/.hermes}/skills/homemanager-ai/scripts/hm_browser.py" open --wait
```

1. A browser window opens with the "HomeManager AI" page.
2. In the address bar, type the HomeManager address you already use and sign in with **your** username, password and second factor, if any.
3. When your system appears, go back to the Terminal and press **Enter**. The browser closes and **the session is kept** for the agent to use.

Do this once. The session works for all three agents. If it expires or HomeManager asks you to sign in again, the agent will tell you: just repeat this step.

Never type your password in the agent's chat. The skill never asks for a password, and it never fills password or verification-code fields.

## 3. Start working

Open the Terminal and start your agent. If it was already running during installation, close it and start it again.

| Agent | Command |
|---|---|
| Codex CLI | `codex` |
| Claude Code | `claude` |
| Hermes Agent | `hermes` |

In the first message, name the skill and your HomeManager address:

> Use the homemanager-ai skill. My HomeManager address is https://YOUR-ADDRESS. List the systems and rooms you can see. Do not change anything.

The agent will ask permission to run the skill's commands (open pages, read screens). Approve them. For changes, the final authorization is always the one in the browser (step 4).

### Example requests

Copy and paste into your agent:

> **Survey:** Use the HomeManager AI skill to access my system and list the available rooms, modules, devices and HomePads.

> **Programming:** Prepare the programming of button 4 of the living-room HomePad to open the shade with a click and stop the movement with a long press.

> **Customization:** Review the keys of the master-suite HomePad and customize their functions and icons according to my instructions.

> **Diagnosis:** Find programming conflicts, shared inputs and keys with no function defined.

> **Documentation:** Produce a technical table of the HomePads, their keys, rooms, functions and programmed events.

> **Verification:** Compare the previous programming with the current one and identify the changes made and the events preserved.

These are the intended capabilities of the experimental version:

| Request | How the skill does it | Validated on a real HomeManager system |
|---|---|---|
| Survey, diagnosis, documentation | Reads the screens and tables HomeManager shows; the agent organizes the result | No |
| Programming, customization | Clicks, fills and selects in the official interface, only after your confirmation in the browser | No |
| Verification | Captures the table before and after and compares both readings | No |

The result depends on what your system's interface shows. If a screen, button or label is not found exactly, the skill stops and says so instead of acting in the wrong place.

## 4. Confirm changes and check the result

1. Before changing anything, the agent shows the plan in the chat: what exists today and what will change.
2. When it runs the plan, the browser opens a **"HomeManager AI — confirmar alterações"** tab with the system address and the exact list of steps, values included.
3. Check the list. Click **Autorizar alterações** to apply or **Recusar** to cancel. The buttons become active after 1 second.
4. Declining, closing the tab or not answering within 3 minutes **changes nothing**.
5. After applying, ask the agent to read the screen again and compare it with the plan, for example: "Compare the previous programming with the current one".
6. Test on site. The system screen does not prove that loads, shades or dimmers actually respond.

Every request, decision and change is recorded in `~/.homemanager-ai/browser/audit.log`.

## Update

When a new version is out, copy the install command from that version's README, on the [Releases](https://github.com/moshe1231/homemanager-ai/releases) page, and run it. There is no automatic update.

## Uninstall

Run the command for your agent:

**Codex CLI**

```sh
(set -eu; r=874603324a37ba5f7b96180b6d84db9697493e66; f=$(mktemp); trap 'rm -f "$f"' EXIT; curl -fsSL --proto =https --proto-redir =https -o "$f" "https://raw.githubusercontent.com/moshe1231/homemanager-ai/$r/scripts/install_skill.py"; printf '%s  %s\n' 98fc686adfd54d722cad7779f63534636e17c8eb44903c969ca005736a178cd1 "$f" | shasum -a 256 -c -; python3 -ISB "$f" uninstall codex --ref "$r")
```

**Claude Code**

```sh
(set -eu; r=874603324a37ba5f7b96180b6d84db9697493e66; f=$(mktemp); trap 'rm -f "$f"' EXIT; curl -fsSL --proto =https --proto-redir =https -o "$f" "https://raw.githubusercontent.com/moshe1231/homemanager-ai/$r/scripts/install_skill.py"; printf '%s  %s\n' 98fc686adfd54d722cad7779f63534636e17c8eb44903c969ca005736a178cd1 "$f" | shasum -a 256 -c -; python3 -ISB "$f" uninstall claude --ref "$r")
```

**Hermes Agent**

```sh
(set -eu; r=874603324a37ba5f7b96180b6d84db9697493e66; f=$(mktemp); trap 'rm -f "$f"' EXIT; curl -fsSL --proto =https --proto-redir =https -o "$f" "https://raw.githubusercontent.com/moshe1231/homemanager-ai/$r/scripts/install_skill.py"; printf '%s  %s\n' 98fc686adfd54d722cad7779f63534636e17c8eb44903c969ca005736a178cd1 "$f" | shasum -a 256 -c -; python3 -ISB "$f" uninstall hermes --ref "$r")
```

This removes only the skill. To also delete the saved HomeManager session and the skill's browser (for all agents), run:

```sh
rm -rf "$HOME/.homemanager-ai"
```

## If the browser does not open

The skill always uses the browser's protection (sandbox) and offers no way to turn it off. If the system does not allow that protection, the browser does not open and the installer prints `browser setup incomplete`. The skill stays installed, and you can repeat the same install command after fixing the cause.

| Situation | What to do |
|---|---|
| The message mentions Python 3.10 | Install Python 3.10 or newer (see [Before you start](#before-you-start-once)) and repeat the install command. |
| Ubuntu 23.10 or newer | Ubuntu blocks the protection for browsers downloaded outside the system. Install [Google Chrome](https://www.google.com/chrome/) and repeat the install command: it tries the browsers it finds and uses the first one that opens with protection. |
| Server, VPS or container without a screen | Not supported. Use the skill on a computer with a screen. |
| The agent says another browser is using the profile | Close the sign-in window (Enter in the Terminal) and ask again. |
| The agent says it cannot open the browser | Approve the command when the agent asks for permission. If the agent blocks network or window access, use its option to allow this command. |

## What has been validated

| Item | Status |
|---|---|
| Install, repeat and uninstall for the three agents | Validated with the commands in this README, in clean folders |
| Browser confirmation: script clicks ignored, decline and timeout without effect, a real click applies | Validated on macOS, with the protected browser, on a test page |
| Survey, programming and customization on a real HomeManager system | **Not validated** in this version |
| An agent running the complete flow end to end | **Not validated** |
| Physical effect of changes | **Not validated** |

Technical details are in the [release notes](docs/RELEASE-v0.1.0.md); you do not need them to use the skill.

## Security and limits

- **Credentials:** the sign-in is always yours, in the browser. The session is stored in `~/.homemanager-ai/browser`. Treat that folder like a password and do not share it.
- **Confirmation:** prevents the agent from approving changes on its own. **It is not absolute isolation:** an agent with Terminal access under the same computer user could, in principle, bypass the skill with another program. Use agents you trust.
- **Opening pages** does not ask for confirmation. The skill tells the agent to open only read-only screens.
- **The interface may change.** The skill reads the screen instead of using fixed internal addresses. If something is not found, it stops.
- **The screen is not the site:** a saved change does not prove physical behavior.

## License

Own code and documentation under the [MIT license](LICENSE.md). Third-party software, marks and materials belong to their owners ([notices](skills/homemanager-ai/NOTICE.md)). HomeManager AI is an independent project, not affiliated with or endorsed by the maker of HomeManager.
