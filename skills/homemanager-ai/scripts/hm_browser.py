#!/usr/bin/env python3
"""Operate the integrator's own HomeManager web session with Playwright.

The operator signs in manually in the browser opened by ``open --wait``; the
profile keeps that session for later commands. Credentials never pass through
this tool. Reads are always allowed. Mutating actions need ``--allow-write``
and are appended to ``audit.log`` in the profile directory; that flag is a
cooperative control for authorized work, not a boundary against a malicious
agent.

Commands (each prints one JSON object):
  open URL [--wait]           launch the persistent browser; --wait keeps it open
  goto URL                    navigate
  snapshot [--limit N]        visible text and the accessibility tree
  tables [--limit N]          visible tables as rows
  capture FILE [--table N]    write a compare_reads.py capture (https only)
  click (--role R --name N | --text T) [--allow-write]
  fill --label L --value V [--allow-write]
  select --label L --value V [--allow-write]
  press --key K [--allow-write]
  screenshot FILE
  selftest                    open about:blank and report the browser version

Global options: --profile DIR, --browser PATH, --headless, --no-sandbox,
--timeout MS. When Playwright is absent here but present in the installer's
venv, the script re-executes itself with that interpreter.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit

HOME_DIR = Path(os.environ.get("HOMEMANAGER_AI_HOME") or Path.home() / ".homemanager-ai")
CONFIG = HOME_DIR / "browser.json"
DEFAULT_PROFILE = HOME_DIR / "browser"
AUDIT = "audit.log"
MUTATING = frozenset({"click", "fill", "select", "press"})


def emit(payload: dict, code: int = 0) -> int:
    print(json.dumps(payload, ensure_ascii=False))
    return code


def fail(code: str, message: str) -> int:
    return emit({"ok": False, "error": code, "message": message}, 3 if code == "WRITE_NOT_AUTHORIZED" else 2)


def load_config() -> dict:
    try:
        value = json.loads(CONFIG.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def reexec_into_venv() -> None:
    if os.environ.get("HOMEMANAGER_AI_REEXEC") == "1":
        return
    candidate = HOME_DIR / "venv" / "bin" / "python"
    try:
        same = Path(sys.prefix).resolve() == (HOME_DIR / "venv").resolve()
    except OSError:
        same = False
    if candidate.is_file() and not same:
        os.execve(
            str(candidate),
            [str(candidate), str(Path(__file__).resolve()), *sys.argv[1:]],
            {**os.environ, "HOMEMANAGER_AI_REEXEC": "1"},
        )


def browser_path(arg: str | None) -> str | None:
    if arg:
        return arg
    if os.environ.get("HM_BROWSER"):
        return os.environ["HM_BROWSER"]
    value = load_config().get("executable")
    return value if isinstance(value, str) and Path(value).is_file() else None


def audit(profile: Path, entry: dict) -> None:
    profile.mkdir(mode=0o700, parents=True, exist_ok=True)
    line = json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **entry}, ensure_ascii=False)
    with (profile / AUDIT).open("a", encoding="utf-8") as stream:
        stream.write(line + "\n")


def capture_document(url: str, target: str, columns: list[str], rows: list[list[str]]) -> dict:
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.netloc:
        raise ValueError("capture requires an https page")
    if not target.strip() or not columns or len(set(columns)) != len(columns) or any(not c.strip() for c in columns):
        raise ValueError("ambiguous table")
    if any(len(row) != len(columns) for row in rows):
        raise ValueError("ragged table")
    stamp = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()) + ".%03dZ" % (int(time.time() * 1000) % 1000)
    return {
        "schema": 1,
        "source": "visible-table",
        "origin": f"{parts.scheme}://{parts.netloc}",
        "target": target,
        "columns": columns,
        "rows": rows,
        "captured_at": stamp,
        "capture_id": str(uuid.uuid4()),
    }


TABLES_JS = """
() => Array.from(document.querySelectorAll('table')).filter(t => {
  const r = t.getBoundingClientRect();
  return r.width > 0 && r.height > 0 && !t.closest('[hidden],[aria-hidden="true"]');
}).map(t => {
  const rows = Array.from(t.rows).filter(r => r.getClientRects().length > 0);
  const cells = r => Array.from(r.cells).map(c => c.innerText.replace(/\\s+/g, ' ').trim());
  let target = '';
  for (let e = t.previousElementSibling; e; e = e.previousElementSibling) {
    if (/^H[1-6]$/.test(e.tagName)) { target = e.innerText.trim(); break; }
  }
  return {target: target || document.title, columns: rows.length ? cells(rows[0]) : [],
          rows: rows.slice(1).map(cells)};
})
"""


STEPS = {
    "goto": ("url",),
    "snapshot": ("limit",),
    "tables": ("limit",),
    "capture": ("file", "table"),
    "click": ("role", "name", "text"),
    "fill": ("label", "value"),
    "select": ("label", "value"),
    "press": ("key",),
    "expect_text": ("text",),
}


def execute(page, steps, args, profile, errors) -> int:
    """Run a bounded list of UI steps in one browser session; writes need --allow-write."""
    if not isinstance(steps, list) or not 0 < len(steps) <= 50:
        return fail("USAGE", "steps must be a non-empty list of at most 50 objects")
    results = []
    for step in steps:
        if not isinstance(step, dict) or len(step) != 1:
            return fail("USAGE", "each step is one object with a single command")
        command, options = next(iter(step.items()))
        if command not in STEPS or (command in MUTATING and not args.allow_write):
            return fail("WRITE_NOT_AUTHORIZED" if command in MUTATING else "USAGE", f"step not allowed: {command}")
        if not isinstance(options, dict) or not set(options) <= set(STEPS[command]):
            return fail("USAGE", f"invalid options for {command}")
        try:
            if command == "goto":
                page.goto(options["url"])
                results.append({"step": command, "url": page.url, "title": page.title()})
            elif command == "snapshot":
                text = page.locator("body").inner_text()[: int(options.get("limit", args.limit))]
                results.append({"step": command, "text": text})
            elif command == "tables":
                found = page.evaluate(TABLES_JS)[: int(options.get("limit", 20))]
                results.append({"step": command, "tables": found})
            elif command == "capture":
                found = page.evaluate(TABLES_JS)
                index = int(options.get("table", 0))
                if index >= len(found):
                    return fail("TABLE_NOT_FOUND", f"page has {len(found)} visible tables")
                table = found[index]
                try:
                    document = capture_document(page.url, table["target"], table["columns"], table["rows"])
                except ValueError as exc:
                    return fail("TABLE_UNSUPPORTED", str(exc))
                Path(options["file"]).write_text(
                    json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
                )
                results.append({"step": command, "file": options["file"], "rows": len(document["rows"])})
            elif command == "click":
                if options.get("role") and options.get("name"):
                    page.get_by_role(options["role"], name=options["name"]).first.click()
                    target = options["name"]
                elif options.get("text"):
                    page.get_by_text(options["text"]).first.click()
                    target = options["text"]
                else:
                    return fail("USAGE", "click needs role+name or text")
                audit(profile, {"action": "click", "target": target, "url": page.url})
                results.append({"step": command, "target": target, "url": page.url})
            elif command == "fill":
                page.get_by_label(options["label"]).first.fill(options["value"])
                audit(profile, {"action": "fill", "target": options["label"], "url": page.url})
                results.append({"step": command, "target": options["label"]})
            elif command == "select":
                page.get_by_label(options["label"]).first.select_option(label=options["value"])
                audit(profile, {"action": "select", "target": options["label"], "url": page.url})
                results.append({"step": command, "target": options["label"]})
            elif command == "press":
                page.keyboard.press(options["key"])
                audit(profile, {"action": "press", "target": options["key"], "url": page.url})
                results.append({"step": command})
            elif command == "expect_text":
                body = page.locator("body").inner_text()
                if options["text"] not in body:
                    return fail("EXPECTATION_FAILED", "expected text not visible")
                results.append({"step": command, "found": True})
        except errors as exc:
            return fail("ACTION_FAILED", str(exc).splitlines()[0][:200])
    return emit({"ok": True, "url": page.url, "steps": results})


def run(args: argparse.Namespace) -> int:
    steps = None
    if args.command == "run":
        try:
            steps = json.loads(Path(args.value).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return fail("USAGE", "steps must be a readable JSON list")
        if not isinstance(steps, list) or not 0 < len(steps) <= 50:
            return fail("USAGE", "steps must be a non-empty list of at most 50 objects")
        for step in steps:
            name = next(iter(step), None) if isinstance(step, dict) and len(step) == 1 else None
            if name in MUTATING and not args.allow_write:
                return fail(
                    "WRITE_NOT_AUTHORIZED", "repeat with --allow-write only after explicit operator authorization"
                )
    if args.command in MUTATING and not args.allow_write:
        return fail("WRITE_NOT_AUTHORIZED", "repeat with --allow-write only after explicit operator authorization")
    profile = Path(args.profile).expanduser()
    profile.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        from playwright.sync_api import Error as PlaywrightError
        from playwright.sync_api import sync_playwright
    except ImportError:
        return fail("PLAYWRIGHT_MISSING", "Playwright is not installed; run the installer again")

    launch: dict[str, object] = {
        "user_data_dir": str(profile),
        "headless": bool(args.headless),
        "timeout": args.timeout,
    }
    executable = browser_path(args.browser)
    if executable:
        launch["executable_path"] = executable
    if args.no_sandbox or os.environ.get("HOMEMANAGER_AI_NO_SANDBOX") == "1":
        launch["args"] = ["--no-sandbox"]

    with sync_playwright() as playwright:
        try:
            context = playwright.chromium.launch_persistent_context(**launch)
        except PlaywrightError as exc:
            return fail("BROWSER_UNAVAILABLE", str(exc).splitlines()[0][:200])
        try:
            page = context.pages[0] if context.pages else context.new_page()
            page.set_default_timeout(args.timeout)
            command = args.command
            if command not in {"open", "goto", "run"} and args.url:
                page.goto(args.url)
            if command == "run":
                return execute(page, steps, args, profile, PlaywrightError)
            if command == "open":
                page.goto(args.value)
                if args.wait:
                    print(json.dumps({"ok": True, "profile": str(profile), "url": page.url}), flush=True)
                    try:
                        input("Sign in, then press Enter to close the browser...\n")
                    except EOFError:
                        pass
                return emit({"ok": True, "profile": str(profile), "url": page.url})
            if command == "selftest":
                page.goto("about:blank")
                browser = context.browser
                return emit({"ok": True, "version": browser.version if browser else "unknown"})
            if command == "goto":
                page.goto(args.value)
                return emit({"ok": True, "url": page.url, "title": page.title()})
            if command == "screenshot":
                page.screenshot(path=args.value, full_page=True)
                return emit({"ok": True, "file": args.value})
            if command == "snapshot":
                text = page.locator("body").inner_text()[: args.limit]
                try:
                    tree = page.locator("body").aria_snapshot()[: args.limit]
                except Exception:  # noqa: BLE001 -- older Playwright without aria_snapshot
                    tree = ""
                return emit({"ok": True, "url": page.url, "title": page.title(), "text": text, "tree": tree})
            if command in {"tables", "capture"}:
                found = page.evaluate(TABLES_JS)
                if command == "tables":
                    return emit({"ok": True, "url": page.url, "count": len(found), "tables": found[: args.limit]})
                if args.table >= len(found):
                    return fail("TABLE_NOT_FOUND", f"page has {len(found)} visible tables")
                table = found[args.table]
                try:
                    document = capture_document(page.url, table["target"], table["columns"], table["rows"])
                except ValueError as exc:
                    return fail("TABLE_UNSUPPORTED", str(exc))
                Path(args.value).write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                return emit(
                    {
                        "ok": True,
                        "file": args.value,
                        "rows": len(document["rows"]),
                        "columns": len(document["columns"]),
                        "target": document["target"],
                    }
                )

            if command == "click":
                if args.role and args.name:
                    page.get_by_role(args.role, name=args.name).first.click()
                elif args.text:
                    page.get_by_text(args.text).first.click()
                else:
                    return fail("USAGE", "click needs --role and --name, or --text")
                audit(profile, {"action": "click", "target": args.name or args.text, "url": page.url})
                return emit({"ok": True, "action": "click", "url": page.url, "title": page.title()})
            if command == "fill":
                page.get_by_label(args.label).first.fill(args.value)
                audit(profile, {"action": "fill", "target": args.label, "url": page.url})
                return emit({"ok": True, "action": "fill", "url": page.url})
            if command == "select":
                page.get_by_label(args.label).first.select_option(label=args.value)
                audit(profile, {"action": "select", "target": args.label, "url": page.url})
                return emit({"ok": True, "action": "select", "url": page.url})
            if command == "press":
                page.keyboard.press(args.key)
                audit(profile, {"action": "press", "target": args.key, "url": page.url})
                return emit({"ok": True, "action": "press", "url": page.url})
            return fail("UNKNOWN_COMMAND", command)
        except PlaywrightError as exc:
            return fail("ACTION_FAILED", str(exc).splitlines()[0][:200])
        finally:
            context.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "command",
        choices=(
            "open",
            "goto",
            "snapshot",
            "tables",
            "capture",
            "click",
            "fill",
            "select",
            "press",
            "screenshot",
            "selftest",
            "run",
        ),
    )
    parser.add_argument("value", nargs="?", help="URL, file or key depending on the command")
    parser.add_argument("--wait", action="store_true")
    parser.add_argument("--url")
    parser.add_argument("--limit", type=int, default=20000)
    parser.add_argument("--table", type=int, default=0)
    parser.add_argument("--role")
    parser.add_argument("--name")
    parser.add_argument("--text")
    parser.add_argument("--label")
    parser.add_argument("--value-arg")
    parser.add_argument("--key")
    parser.add_argument("--allow-write", action="store_true")
    parser.add_argument("--profile", default=str(DEFAULT_PROFILE))
    parser.add_argument("--browser")
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--no-sandbox", action="store_true")
    parser.add_argument("--timeout", type=int, default=15000)
    args = parser.parse_args(argv)
    if args.command in {"fill", "select"}:
        args.value = args.value_arg
    if args.command == "run" and not args.value:
        return fail("USAGE", "run requires a steps JSON file")
    if args.command in {"open", "goto"} and not args.value:
        return fail("USAGE", f"{args.command} requires a URL")
    if args.command in {"capture", "screenshot"} and not args.value:
        return fail("USAGE", f"{args.command} requires a file")
    return run(args)


if __name__ == "__main__":
    try:
        import playwright  # noqa: F401
    except ImportError:
        reexec_into_venv()
    sys.exit(main())
