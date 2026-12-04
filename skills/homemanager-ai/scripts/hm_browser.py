#!/usr/bin/env python3
"""Operate the integrator's own HomeManager web session with Playwright.

The integrator signs in manually in the browser opened by ``open --wait``; the
profile keeps that session for later commands. Credentials never pass through
this tool, and fields that look like credentials are never filled.

Changes run only inside ``run STEPS.json`` and only after the integrator
approves them in the visible browser: the driver opens its own confirmation
tab, separate from the official page, with the system and the exact remaining
steps, and waits for a real (trusted) click on "Autorizar alterações". No
argument, environment variable, step or page script can approve it. Declining,
closing the tab or waiting more than three minutes changes nothing. Requests,
decisions, every change, failures and completion are appended to ``audit.log``
in the profile directory. A same-user browser profile is NOT isolated from an
agent with shell access; this confirmation is not such a security boundary.

Commands (each prints one JSON object):
  open [URL] [--wait]         launch the visible persistent browser; without URL it shows a
                              start page and the integrator types the address; --wait
                              keeps it open until Enter, then closes it keeping the session
  goto URL                    navigate (https only)
  snapshot [--limit N]        visible text and the accessibility tree
  tables [--limit N]          visible tables as rows
  capture FILE [--table N]    write a compare_reads.py capture (https only)
  screenshot FILE
  selftest                    open about:blank and report the browser version
  run STEPS.json              up to 50 steps: goto, snapshot, tables, capture,
                              expect_text, and the changes click, fill, select,
                              press (navigation keys only: no characters or
                              paste, though Space/Enter act on a focused field),
                              confirmed by the integrator; locators are exact

Global options: --profile DIR, --browser PATH, --headless (reads only),
--timeout MS. When Playwright is absent here but present in the installer's
venv, the script re-executes itself with that interpreter.
"""

from __future__ import annotations

import argparse
import contextlib
import html
import json
import os
import re
import sys
import time
import unicodedata
import uuid
from pathlib import Path
from urllib.parse import urlsplit

HOME_DIR = Path(os.environ.get("HOMEMANAGER_AI_HOME") or Path.home() / ".homemanager-ai")
CONFIG = HOME_DIR / "browser.json"
DEFAULT_PROFILE = HOME_DIR / "browser"
AUDIT = "audit.log"
# Many web apps sign in with session cookies, which Chromium drops when the browser closes.
# Each driver run is a new browser process, so the login is kept here (0600, in the profile).
SESSION = "session.json"
MUTATING = frozenset({"click", "fill", "select", "press"})
CONFIRM_SECONDS = 180
CREDENTIAL_LABEL = re.compile(
    r"senha|password|passwd|passphrase|pass ?code|\bpass\b|\bpwd\b|token|secret|segredo|credencia"
    r"|chave (de acesso|secreta|de api)|api ?key|c[oó]digo (de verifica|de acesso|de seguran)"
    r"|(verification|security|access|one[- ]time) code|\b(otp|totp|pin|2fa|mfa)\b",
    re.I,
)
# Default-ignorable or blank-looking code points outside the Cc/Cf/Co/Cs/Cn/Zl/Zp categories.
IGNORABLE = frozenset({0x034F, 0x115F, 0x1160, 0x17B4, 0x17B5, 0x2800, 0x3164, 0xFFA0})
# Keys that move focus or confirm. No paste or characters; Space/Enter still act on a focused field.
NAVIGATION_KEYS = frozenset(
    {"Enter", "Tab", "Shift+Tab", "Escape", "Space", "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"}
    | {"Home", "End", "PageUp", "PageDown"}
)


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


def browser_path(arg: str | None, installed_only: bool = False) -> str | None:
    """Runs with changes use only the browser recorded by the installer, never a per-call choice."""
    if arg and not installed_only:
        return arg
    if os.environ.get("HM_BROWSER") and not installed_only:
        return os.environ["HM_BROWSER"]
    value = load_config().get("executable")
    return value if isinstance(value, str) and Path(value).is_file() else None


def audit(profile: Path, entry: dict) -> None:
    profile.mkdir(mode=0o700, parents=True, exist_ok=True)
    line = json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **entry}, ensure_ascii=False)
    fd = os.open(profile / AUDIT, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    os.fchmod(fd, 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as stream:
        stream.write(line + "\n")


def save_session(context, profile: Path) -> None:
    cookies = context.cookies()
    fd = os.open(profile / SESSION, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.fchmod(fd, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump(cookies, stream)


def restore_session(context, profile: Path) -> None:
    try:
        cookies = json.loads((profile / SESSION).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    if not isinstance(cookies, list):
        return
    now = time.time()
    alive = [c for c in cookies if isinstance(c, dict) and (c.get("expires", -1) in (-1, None) or c["expires"] > now)]
    if alive:
        context.add_cookies(alive)


def capture_document(url: str, target: str, columns: list[str], rows: list[list[str]]) -> dict:
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.netloc:
        raise ValueError("capture requires an https page")
    strings = isinstance(columns, list) and all(isinstance(c, str) for c in columns)
    if not (isinstance(target, str) and strings and isinstance(rows, list)) or any(
        not isinstance(row, list) or not all(isinstance(cell, str) for cell in row) for row in rows
    ):
        raise ValueError("unexpected table data")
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

# The confirmation is a separate tab created by the driver, not part of the official page:
# scripts or styles of the HomeManager page cannot read, restyle or answer it. Only a real
# (trusted) click, after a short activation delay, records the decision.
CONFIRM_HTML = """<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'nonce-{nonce}'">
<title>HomeManager AI — confirmar alterações</title>
<style>body{{font:15px system-ui,sans-serif;max-width:760px;margin:40px auto;padding:0 20px;color:#111}}
li{{margin:4px 0;font-family:ui-monospace,monospace;white-space:pre-wrap;word-break:break-all}}
button{{font-size:16px;padding:8px 16px;margin-right:12px}}</style></head>
<body><h1>HomeManager AI — confirmar alterações</h1>
<p><strong>Sistema:</strong> {origin}<br><strong>Página:</strong> {title}</p>
<p>O agente pediu para executar, nesta ordem, na página acima:</p>
<ol>{steps}</ol>
<p>Autorize somente se você é o responsável técnico por este sistema e confere estes passos.
Recusar, fechar esta aba ou não responder em {minutes} minutos não altera nada.</p>
<p><button id="decline" disabled>Recusar</button><button id="approve" disabled>Autorizar alterações</button></p>
<script nonce="{nonce}">
(() => {{
  const buttons = [document.getElementById('decline'), document.getElementById('approve')];
  const decide = value => event => {{
    if (!event.isTrusted || window.hmDecision) return;
    window.hmDecision = value;
    buttons.forEach(b => {{ b.disabled = true; }});
  }};
  buttons[0].addEventListener('click', decide('decline'));
  buttons[1].addEventListener('click', decide('approve'));
  setTimeout(() => {{ buttons.forEach(b => {{ b.disabled = false; }}); buttons[0].focus(); }}, 1000);
}})();
</script></body></html>
"""

START_PAGE = """<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<title>HomeManager AI — login</title><style>body{font:16px system-ui,sans-serif;max-width:640px;
margin:60px auto;padding:0 20px;color:#111}</style></head><body>
<h1>HomeManager AI</h1>
<p>Digite na barra de endereços o endereço do seu HomeManager e entre com o seu usuário e senha.</p>
<p>Depois do login, volte ao terminal e pressione <strong>Enter</strong> para fechar este navegador.
A sessão fica salva para o agente usar.</p>
<p lang="en">Type your HomeManager address in the address bar and sign in. Then return to the terminal
and press <strong>Enter</strong> to close this browser; the session is kept.</p>
</body></html>
"""


STEPS = {
    "goto": (("url",), ()),
    "snapshot": ((), ("limit",)),
    "tables": ((), ("limit",)),
    "capture": (("file",), ("table",)),
    "expect_text": (("text",), ()),
    "click": ((), ("role", "name", "text")),
    "fill": (("label", "value"), ()),
    "select": (("label", "value"), ()),
    "press": (("key",), ()),
}


def valid_url(value) -> bool:
    """Only ordinary HTTPS navigation, never executable or local URL schemes."""
    if not isinstance(value, str) or any(ord(c) <= 32 or c == "\\" for c in value):
        return False
    try:
        parsed = urlsplit(value)
        return bool(
            parsed.scheme == "https"
            and parsed.hostname
            and parsed.port != 0
            and parsed.username is None
            and parsed.password is None
        )
    except ValueError:
        return False


def validate(steps) -> tuple[str, str] | None:
    """Check the whole list before the browser starts or any step runs."""
    if not isinstance(steps, list) or not 0 < len(steps) <= 50:
        return "USAGE", "steps must be a non-empty list of at most 50 objects"
    for step in steps:
        if not isinstance(step, dict) or len(step) != 1:
            return "USAGE", "each step is one object with a single command"
        command, options = next(iter(step.items()))
        if command not in STEPS or not isinstance(options, dict):
            return "USAGE", f"step not allowed: {command}"
        required, optional = STEPS[command]
        if not set(required) <= set(options) <= {*required, *optional}:
            return "USAGE", f"invalid options for {command}"
        for key, value in options.items():
            number = key in ("limit", "table")
            if (type(value) is not int or value < 0) if number else (not isinstance(value, str) or not value):
                return "USAGE", f"invalid options for {command}"
            if not number and any(invisible(c) for c in value):
                return "USAGE", "invisible or control characters are not allowed in steps"
        if command == "click" and not ({"role", "name"} == set(options) or set(options) == {"text"}):
            return "USAGE", "click needs role+name or text"
        if command == "goto" and not valid_url(options["url"]):
            return "INVALID_URL", "navigation requires an HTTPS URL without embedded credentials"
        if command in ("fill", "select") and credential_text(options["label"]):
            return "CREDENTIAL_FIELD", "credential fields are filled only by the integrator"
        if command == "press" and options["key"] not in NAVIGATION_KEYS:
            return "USAGE", "press accepts only navigation keys: " + ", ".join(sorted(NAVIGATION_KEYS))
    return None


def invisible(c: str) -> bool:
    code = ord(c)
    return (
        unicodedata.category(c) in ("Cc", "Cf", "Co", "Cs", "Cn", "Zl", "Zp")
        or code in IGNORABLE
        or 0x180B <= code <= 0x180F
        or 0xFE00 <= code <= 0xFE0F
        or 0xE0000 <= code <= 0xE0FFF
    )


def credential_text(text: str) -> bool:
    return bool(CREDENTIAL_LABEL.search(unicodedata.normalize("NFKC", text)))


def outside_runtime(path: str, profile: Path) -> bool:
    """Captures and screenshots never land in the profile or runtime (audit log, session, venv)."""
    target = Path(path).expanduser().resolve()
    return not any(target.is_relative_to(Path(p).expanduser().resolve()) for p in (profile, HOME_DIR))


def quoted(value) -> str:
    text = json.dumps(str(value), ensure_ascii=False)
    # Make invisible and bidirectional characters visible, so the list shown is the list run.
    return "".join(
        f"\\u{ord(c):04x}" if invisible(c) or (unicodedata.category(c) == "Zs" and c != " ") else c for c in text
    )


def describe(step: dict, redact: bool = False) -> str:
    command, options = next(iter(step.items()))
    parts = []
    for key, value in sorted(options.items()):
        hidden = redact and key == "value" and command in ("fill", "select")
        parts.append(f"{key}=<{len(str(value))} caracteres>" if hidden else f"{key}={quoted(value)}")
    return " ".join([command, *parts])


def origin(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}".lower()


def confirmation_html(shown_origin: str, title: str, pending: list) -> str:
    items = "".join(f"<li>{html.escape(describe(step))}</li>" for step in pending)
    return CONFIRM_HTML.format(
        nonce=uuid.uuid4().hex,
        origin=html.escape(shown_origin),
        title=html.escape(quoted(title[:200])),
        steps=items,
        minutes=CONFIRM_SECONDS // 60,
    )


def show_confirmation(page, pending: list, shown_origin: str):
    """Open the driver's own confirmation tab; the official page is not touched."""
    confirm = page.context.new_page()
    confirm.set_content(confirmation_html(shown_origin, page.title(), pending))
    confirm.bring_to_front()
    return confirm


def await_decision(confirm, seconds: float = CONFIRM_SECONDS) -> str:
    """Wait, with a deadline kept by the driver, for the integrator's click in the confirmation tab."""
    print("Waiting for the integrator to confirm the changes in the browser...", file=sys.stderr, flush=True)
    deadline = time.monotonic() + seconds
    try:
        while time.monotonic() < deadline:
            if confirm.is_closed():
                return "closed"
            value = confirm.evaluate("() => window.hmDecision || null")
            if value in ("approve", "decline"):
                return value
            confirm.wait_for_timeout(200)
        return "timeout"
    finally:
        with contextlib.suppress(Exception):  # already closed by the integrator or the browser
            confirm.close()


def credential_field(locator) -> bool:
    def attr(name: str) -> str:
        value = locator.get_attribute(name)
        return value if isinstance(value, str) else ""

    kind, autocomplete = attr("type").lower(), attr("autocomplete").lower()
    if kind == "password" or "password" in autocomplete or "one-time-code" in autocomplete:
        return True
    return any(credential_text(attr(name)) for name in ("name", "id", "aria-label", "placeholder"))


def change(page, command: str, options: dict, profile: Path) -> int | None:
    # Exact, strict locators: an ambiguous or partial match fails instead of acting on .first.
    if command == "click":
        if options.get("role"):
            page.get_by_role(options["role"], name=options["name"], exact=True).click()
        else:
            page.get_by_text(options["text"], exact=True).click()
        target = options.get("name") or options.get("text")
        entry = {"action": command, "target": target}
    elif command in ("fill", "select"):
        locator = page.get_by_label(options["label"], exact=True)
        if credential_field(locator):
            audit(
                profile, {"event": "refused", "reason": "credential field", "target": options["label"], "url": page.url}
            )
            return fail("CREDENTIAL_FIELD", "credential fields are filled only by the integrator")
        if command == "fill":
            locator.fill(options["value"])
        else:
            locator.select_option(label=options["value"])
        entry = {"action": command, "target": options["label"], "value": options["value"]}
    else:
        page.keyboard.press(options["key"])
        entry = {"action": command, "target": options["key"]}
    audit(profile, {"event": "change", **entry, "url": page.url})
    return None


def execute(page, steps, args, profile, errors) -> int:
    """Run the steps; the first change waits for the integrator's decision in the browser."""
    problem = validate(steps)
    if problem:
        return fail(*problem)
    for step in steps:
        command, options = next(iter(step.items()))
        if command == "capture" and not outside_runtime(options["file"], profile):
            return fail("USAGE", "capture files cannot be written inside the browser profile or runtime")
    first = next((i for i, step in enumerate(steps) if next(iter(step)) in MUTATING), None)
    approved = None
    results = []

    def stop(step: dict, code: str, message: str) -> int:
        if approved is not None:
            try:
                audit(profile, {"event": "failed", "step": describe(step, redact=True), "error": code, "url": page.url})
            except OSError:
                message += " (audit log unavailable)"
        return fail(code, message)

    for index, step in enumerate(steps):
        command, options = next(iter(step.items()))
        if index == first:
            if not valid_url(page.url):
                return fail("INVALID_URL", "changes are confirmed only on an HTTPS page of the system")
            shown = origin(page.url)
            pending = steps[index:]
            request = {
                "event": "confirmation_requested",
                "url": page.url,
                "steps": [describe(s, True) for s in pending],
            }
            try:
                audit(profile, request)
            except OSError:
                return fail("AUDIT_UNAVAILABLE", "changes need a writable audit log")
            try:
                decision = await_decision(show_confirmation(page, pending, shown))
            except errors:
                decision = "closed"
            try:
                audit(profile, {"event": "confirmation", "decision": decision, "url": page.url})
            except OSError:
                return fail("AUDIT_UNAVAILABLE", "changes need a writable audit log")
            if decision != "approve":
                return fail("WRITE_NOT_AUTHORIZED", f"the integrator did not approve the changes ({decision})")
            approved = shown
            with contextlib.suppress(errors):
                page.bring_to_front()
        if approved is not None:
            where = options["url"] if command == "goto" else page.url
            if origin(where) != approved:
                audit(
                    profile,
                    {"event": "refused", "reason": "origin changed", "step": describe(step, True), "url": page.url},
                )
                return fail("ORIGIN_CHANGED", f"approval covers only {approved}")
        try:
            if command in MUTATING:
                refused = change(page, command, options, profile)
                if refused is not None:
                    return refused
                results.append({"step": command, "url": page.url})
            elif command == "goto":
                page.goto(options["url"])
                if approved is not None:
                    audit(profile, {"event": "navigate", "url": page.url})
                results.append({"step": command, "url": page.url, "title": page.title()})
            elif command == "snapshot":
                text = page.locator("body").inner_text()[: int(options.get("limit", args.limit))]
                results.append({"step": command, "text": text})
            elif command == "tables":
                found = page.evaluate(TABLES_JS)[: int(options.get("limit", 20))]
                results.append({"step": command, "tables": found})
            elif command == "capture":
                found = page.evaluate(TABLES_JS)
                index_ = int(options.get("table", 0))
                if index_ >= len(found):
                    return stop(step, "TABLE_NOT_FOUND", f"page has {len(found)} visible tables")
                table = found[index_]
                try:
                    document = capture_document(page.url, table["target"], table["columns"], table["rows"])
                except ValueError as exc:
                    return stop(step, "TABLE_UNSUPPORTED", str(exc))
                Path(options["file"]).write_text(
                    json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
                )
                results.append({"step": command, "file": options["file"], "rows": len(document["rows"])})
            elif command == "expect_text":
                if options["text"] not in page.locator("body").inner_text():
                    return stop(step, "EXPECTATION_FAILED", "expected text not visible")
                results.append({"step": command, "found": True})
        except (errors, OSError, LookupError, TypeError, ValueError, AttributeError) as exc:
            return stop(step, "ACTION_FAILED", (str(exc).splitlines() or [type(exc).__name__])[0][:200])
    if approved is not None:
        try:
            audit(profile, {"event": "completed", "url": page.url, "steps": len(steps) - first})
        except OSError:
            return fail("AUDIT_UNAVAILABLE", "changes were applied but the completion could not be logged")
    return emit({"ok": True, "url": page.url, "steps": results})


def run(args: argparse.Namespace) -> int:
    steps = None
    writes = False
    if args.command == "run":
        try:
            steps = json.loads(Path(args.value).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return fail("USAGE", "steps must be a readable JSON list")
        problem = validate(steps)
        if problem:
            return fail(*problem)
        writes = any(next(iter(step)) in MUTATING for step in steps)
        if writes and args.headless:
            return fail("WRITE_NOT_AUTHORIZED", "changes need the visible browser so the integrator can confirm them")
    navigates = args.command == "goto" or (args.command == "open" and args.value)
    if (navigates and not valid_url(args.value)) or (args.url is not None and not valid_url(args.url)):
        return fail("INVALID_URL", "navigation requires an HTTPS URL without embedded credentials")
    profile = Path(args.profile).expanduser()
    if args.command in {"capture", "screenshot"} and not outside_runtime(args.value, profile):
        return fail("USAGE", f"{args.command} files cannot be written inside the browser profile or runtime")
    profile.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        from playwright.sync_api import Error as PlaywrightError
        from playwright.sync_api import sync_playwright
    except ImportError:
        return fail("PLAYWRIGHT_MISSING", "Playwright is not installed; run the installer again")

    launch: dict[str, object] = {
        "user_data_dir": str(profile),
        "headless": not (writes or args.command == "open"),
        "chromium_sandbox": True,
        "timeout": args.timeout,
    }
    executable = browser_path(args.browser, installed_only=writes)
    if executable:
        launch["executable_path"] = executable

    with sync_playwright() as playwright:
        try:
            context = playwright.chromium.launch_persistent_context(**launch)
        except PlaywrightError as exc:
            return fail("BROWSER_UNAVAILABLE", str(exc).splitlines()[0][:200])
        try:
            with contextlib.suppress(PlaywrightError, TypeError, ValueError):
                restore_session(context, profile)
            page = context.pages[0] if context.pages else context.new_page()
            page.set_default_timeout(args.timeout)
            command = args.command
            if command not in {"open", "goto", "run"} and args.url:
                page.goto(args.url)
            if command == "run":
                return execute(page, steps, args, profile, PlaywrightError)
            if command == "open":
                if args.value:
                    page.goto(args.value)
                else:
                    page.set_content(START_PAGE)
                if args.wait:
                    print(json.dumps({"ok": True, "profile": str(profile), "url": page.url}), flush=True)
                    try:
                        input(
                            "Faça o login no navegador e pressione Enter aqui para fechá-lo (a sessão fica salva).\n"
                            "Sign in in the browser, then press Enter here to close it (the session is kept).\n"
                        )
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

            return fail("UNKNOWN_COMMAND", command)
        except PlaywrightError as exc:
            return fail("ACTION_FAILED", str(exc).splitlines()[0][:200])
        finally:
            with contextlib.suppress(PlaywrightError, OSError, TypeError, ValueError):
                save_session(context, profile)
            context.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "command",
        choices=("open", "goto", "snapshot", "tables", "capture", "screenshot", "selftest", "run"),
    )
    parser.add_argument("value", nargs="?", help="URL or file depending on the command")
    parser.add_argument("--wait", action="store_true")
    parser.add_argument("--url")
    parser.add_argument("--limit", type=int, default=20000)
    parser.add_argument("--table", type=int, default=0)
    parser.add_argument("--profile", default=str(DEFAULT_PROFILE))
    parser.add_argument("--browser")
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--timeout", type=int, default=15000)
    args = parser.parse_args(argv)
    if args.command == "run" and not args.value:
        return fail("USAGE", "run requires a steps JSON file")
    if args.command == "goto" and not args.value:
        return fail("USAGE", "goto requires a URL")
    if args.command in {"capture", "screenshot"} and not args.value:
        return fail("USAGE", f"{args.command} requires a file")
    return run(args)


if __name__ == "__main__":
    try:
        import playwright  # noqa: F401
    except ImportError:
        reexec_into_venv()
    sys.exit(main())
