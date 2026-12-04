# First task: what would change on the living-room keypad?

**Looking to install the skill in your own agent?** Start with the [English README](../README.en.md). This page covers the optional simulator, not the normal installation.

This private preview reads one fictional project, `system-a`. There is **no home controller to configure**: do not enter a residential URL, login or token. No devices are operated. You can complete the task without an AI account, Hermes, Docker, a VPS or administrator privileges.

## Install and try it

1. Obtain the trusted folder for this delivery from the maintainer. For a private GitHub delivery, open the agreed **exact revision** in the browser, choose **Code → Download ZIP**, and extract the whole folder. The previous commit `6876f9afa338a7aa4388fa1c23c3187097745fb1` documents the underlying installer; it predates this launcher. There is no public release.
2. On Linux, open a terminal in the extracted folder containing `homemanager`. Use a normal user account with Bash and CPython 3.12 or 3.14 including `venv` and `ensurepip`. Run **`./homemanager`** (or `bash ./homemanager` if the archive lost the executable permission). In the Portuguese menu choose **1 Instalar**. Press Enter for standalone on a new install. Review the proposed destination, then type **`sim`** to confirm; Enter cancels. The default destination is `$HOME/homemanager-preview`. The automatic check should show `SIMULADOR | Diagnóstico` and `Efeitos físicos: 0`.
3. Run **`./homemanager demo`**. It lists rooms and equipment, analyzes wiring, shows a plan and its differences, checks the exported plan, and prints a report. Look for `KP-SALA-1`, button 4: the proposed click replaces a toggle with a shade-open binding; hold gains a shade-stop binding. Two operations are proposed, 64 events are excluded, and no command is sent. The content hash is not an approval.

Keep the extracted folder and reopen it to run `./homemanager doctor` or `./homemanager demo` another day. There is no shell setup or background service. The installer normally fetches hash-locked wheels from PyPI. If support supplied wheels for your machine and Python, start with `./homemanager --wheelhouse "/absolute/path/to/wheels"`; missing or incorrect wheels stop the installation. With both Python versions installed, 3.12 is preferred; set `HOMEMANAGER_PYTHON` to the absolute path of the appropriate interpreter if needed. The launcher does not install Python.

## Use an existing agent (optional)

Select Codex CLI, Claude Code or Hermes when installing, or use **4 Atualizar** to change the selection. Enter preserves existing adapters; specifying adapters replaces the entire set. After setup, choose **3 Usar com meu agente** or run `./homemanager agent codex` (alternatives: `claude`, `hermes`). It prints, but does not execute, the command for that client with its dedicated workspace/configuration and session-only PATH. If the binary is missing, use the standalone demo. Do not copy a login or use a production profile. Use only synthetic data in a dedicated test account: a workspace is not a sandbox, and a hosted model may receive prompts and results.

Ask: “List the rooms and devices. Find wiring conflicts. Show which keys would change and why. Give the hash and exclusions, and do not apply anything.” Compare against `./homemanager demo`. The local install needs neither model inference nor QA infrastructure. Proving that a specific agent selected the skill and called the CLI is a separate acceptance test. Any future residential authentication would have to occur outside the agent; it is not part of this preview.

## Update, recover or remove

Close agent clients first. From a new trusted source revision run `./homemanager update`; after interrupted **publication** run `./homemanager recover`. To remove the managed core and links run `./homemanager uninstall`. Each operation previews its changes. Use `--dry-run` for preview only; without a terminal an explicit `--apply` is required to make changes. Work files are preserved. Do not delete an unrecognized folder or bypass a refusal. Use a new destination with `--prefix "$HOME/homemanager-preview-2"` and repeat that option on subsequent commands.

See [installer details](INSTALL-PREVIEW.md) for offline preparation and recovery, and the [Portuguese tutorial](QUICK-START.md) for individual CLI commands. The previous candidate's M5 test is not qualification of this new launcher; no Windows or WSL qualification is implied.
