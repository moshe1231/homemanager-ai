# Local Engineering Preview: inspect a home and propose a keypad change

Private evaluation only. This preview works with a fictional project in memory. It does not log into Home Manager, execute plans or operate devices. You do not need an LLM, Docker, a VPS, or Hermes.

Use a non-root Linux account, a trusted copy of this private repository, and CPython 3.12 or 3.14 with `venv`. From the repository root, choose a new directory under your private home:

```bash
P="$HOME/homemanager-preview"
python3.12 -IB scripts/install_preview.py install --prefix "$P" --agent standalone --dry-run
python3.12 -IB scripts/install_preview.py install --prefix "$P" --agent standalone --apply
export PATH="$P/current/bin:$PATH"
homemanager-ai doctor --json
homemanager-ai inventory --project system-a
homemanager-ai analyze --json
homemanager-ai plan --json
homemanager-ai diff
homemanager-ai export | homemanager-ai validate --plan - --json
homemanager-ai report
```

Check for `SIMULADOR`, zero physical effects and a valid plan. On keypad `KP-SALA-1`, button 4, the proposed click replaces a toggle with a shade-open binding; hold acquires a shade-stop binding. Neither action is sent. Review the two predicted changes, the unchanged/excluded events and their reasons. `inventory --json` includes the observed snapshot. The plan hash identifies content; it never grants approval. Unknown commands and ambiguous targets must fail.

For a client integration, replace `--agent standalone` with `--agent codex`, `--agent claude` or `--agent hermes` (repeatable). Launch Codex CLI or Claude Code in `$P/workspace`, with the CLI on the session PATH. Hermes discovery uses a dedicated `HERMES_HOME="$P/hermes-home"`. Use your own approved test environment. The same skill teaches all clients to request the CLI evidence, not reconstruct the planner. Ask: “List rooms and devices. Find wiring conflicts. Show which keys would change and why, report the plan hash and exclusions, and do not apply anything.” Local CLI processing is not proof of offline inference; a hosted model may receive prompts and results. A chat subscription does not guarantee access to a particular client or API.

For offline installation use a matching local wheelhouse. To update, first run `python3.12 -IB scripts/install_preview.py update --prefix "$P" --dry-run`; use `--apply` after checking the preview. Substitute `recover` after an interrupted publication, or `uninstall` to remove the managed core and links. Uninstall preserves workspace data. A collision is a reason to stop, not force an overwrite. See [installation and recovery](INSTALL-PREVIEW.md) and the [full tutorial in Portuguese](QUICK-START.md). macOS/Windows are not qualified by a Linux run. This is not a public release or a manufacturer-endorsed product.
