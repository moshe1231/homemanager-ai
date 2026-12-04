"""Contract checks for the Playwright driver; no portal, account or network."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/homemanager-ai/scripts/hm_browser.py"


def module():
    spec = importlib.util.spec_from_file_location("hm_browser_under_test", SCRIPT)
    assert spec and spec.loader
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


def call(argv):
    driver = module()
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = driver.main(argv)
    return code, json.loads(out.getvalue())


class CaptureTest(unittest.TestCase):
    def test_builds_the_comparator_document_from_a_visible_table(self):
        doc = module().capture_document(
            "https://portal.example:9443/report?x=1", "Sistema: A", ["Teclado", "Ações"], [["K1", "D1:ON"]]
        )
        self.assertEqual(
            set(doc), {"schema", "source", "origin", "target", "columns", "rows", "captured_at", "capture_id"}
        )
        self.assertEqual(
            (doc["schema"], doc["source"], doc["origin"]), (1, "visible-table", "https://portal.example:9443")
        )
        self.assertRegex(doc["captured_at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$")

    def test_rejects_http_duplicate_headers_and_ragged_rows(self):
        driver = module()
        for args in (
            ("http://portal.example/report", "Sistema", ["A"], []),
            ("https://portal.example", "", ["A"], []),
            ("https://portal.example", "Sistema", ["A", "A"], []),
            ("https://portal.example", "Sistema", ["A", " "], []),
            ("https://portal.example", "Sistema", ["A", "B"], [["x"]]),
        ):
            with self.subTest(args=args), self.assertRaises(ValueError):  # noqa: PT027 -- stdlib suite
                driver.capture_document(*args)


WRITES = [
    {"click": {"role": "button", "name": "Editar"}},
    {"fill": {"label": "Rótulo", "value": "Sala"}},
    {"click": {"role": "button", "name": "Salvar"}},
    {"expect_text": {"text": "Salvo"}},
]


def steps_file(steps):
    handle = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)  # noqa: SIM115 -- closed below
    with handle:
        json.dump(steps, handle)
    return handle.name


class ConfirmationTest(unittest.TestCase):
    """The agent cannot approve a write: only a decision recorded in the browser page counts."""

    def setUp(self):
        from unittest.mock import MagicMock

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.profile = Path(tmp.name)
        self.page = MagicMock()
        self.page.url = "https://portal.example/teclado"
        self.page.title.return_value = "Teclado sintético"
        self.page.get_by_label.return_value.get_attribute.return_value = "text"

    def execute(self, steps, decision):
        from types import SimpleNamespace
        from unittest.mock import patch

        driver = module()
        shown = []

        def show(page, pending, shown_origin):
            assert shown_origin == driver.origin(page.url)
            shown.append([driver.describe(step) for step in pending])
            return "sheet"

        with (
            patch.object(driver, "show_confirmation", side_effect=show),
            patch.object(driver, "await_decision", return_value=decision),
            contextlib.redirect_stdout(io.StringIO()) as out,
        ):
            code = driver.execute(self.page, steps, SimpleNamespace(limit=100), self.profile, RuntimeError)
        log = self.profile / "audit.log"
        entries = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
        return code, json.loads(out.getvalue()), shown, entries

    def test_agent_side_flags_and_standalone_writes_are_not_commands(self):
        for argv in (["click", "--text", "Salvar"], ["run", "x.json", "--allow-write"], ["run", "x.json", "--yes"]):
            with self.subTest(argv=argv), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):  # noqa: PT027 -- stdlib suite
                module().main(argv)

    def test_writes_need_the_visible_browser_for_the_integrator(self):
        path = steps_file([{"goto": {"url": "https://portal.example"}}, *WRITES])
        try:
            code, payload = call(["run", path, "--headless"])
        finally:
            Path(path).unlink()
        assert (code, payload["error"]) == (3, "WRITE_NOT_AUTHORIZED")

    def test_declined_or_unanswered_confirmation_changes_nothing(self):
        for decision in ("decline", "timeout", "closed"):
            with self.subTest(decision=decision):
                self.page.reset_mock()
                code, payload, shown, entries = self.execute(WRITES, decision)
                assert (code, payload["error"]) == (3, "WRITE_NOT_AUTHORIZED")
                assert len(shown) == 1 and shown[0][1] == 'fill label="Rótulo" value="Sala"'
                self.page.get_by_role.assert_not_called()
                self.page.get_by_label.return_value.fill.assert_not_called()
                assert [e["event"] for e in entries][-2:] == ["confirmation_requested", "confirmation"]
                assert entries[-1]["decision"] == decision
                (self.profile / "audit.log").unlink()

    def test_approved_steps_run_once_in_order_and_each_change_is_logged(self):
        self.page.locator.return_value.inner_text.return_value = "Salvo: Sala"
        code, payload, shown, entries = self.execute([{"snapshot": {}}, *WRITES], "approve")
        assert code == 0 and payload["ok"], payload
        assert shown == [
            [
                'click name="Editar" role="button"',
                'fill label="Rótulo" value="Sala"',
                'click name="Salvar" role="button"',
                'expect_text text="Salvo"',
            ]
        ]
        self.page.get_by_label.return_value.fill.assert_called_once_with("Sala")
        assert self.page.get_by_role.return_value.click.call_count == 2
        # Exact, strict locators: "Salvar" must not resolve to "Não salvar"; no silent .first.
        self.page.get_by_role.assert_any_call("button", name="Salvar", exact=True)
        self.page.get_by_label.assert_called_with("Rótulo", exact=True)
        changes = [(e["action"], e["target"]) for e in entries if e["event"] == "change"]
        assert changes == [("click", "Editar"), ("fill", "Rótulo"), ("click", "Salvar")]
        assert all(e["url"] == "https://portal.example/teclado" for e in entries)
        assert entries[1]["decision"] == "approve" and entries[-1]["event"] == "completed"
        assert entries[0]["steps"][1] == 'fill label="Rótulo" value=<4 caracteres>'

    def test_failure_after_approval_is_logged(self):
        self.page.locator.return_value.inner_text.return_value = "Erro"
        code, payload, _, entries = self.execute(WRITES, "approve")
        assert (code, payload["error"]) == (2, "EXPECTATION_FAILED")
        assert entries[-1]["event"] == "failed" and entries[-1]["step"] == 'expect_text text="Salvo"'
        self.page.locator.return_value.inner_text.side_effect = OSError("disk")
        code, payload, _, entries = self.execute(WRITES, "approve")
        assert (code, payload["error"], entries[-1]["event"]) == (2, "ACTION_FAILED", "failed")

    def test_press_accepts_only_navigation_keys(self):
        for key in ("Control+V", "a", "Meta+v", "Shift+Insert"):
            with self.subTest(key=key):
                code, payload, shown, _ = self.execute([{"press": {"key": key}}], "approve")
                assert (code, payload["error"], shown) == (2, "USAGE", [])
        code, payload, _, _ = self.execute([{"press": {"key": "Enter"}}], "approve")
        assert code == 0, payload
        self.page.keyboard.press.assert_called_once_with("Enter")

    def test_capture_can_never_overwrite_the_audit_log(self):
        steps = [WRITES[0], {"capture": {"file": str(self.profile / "audit.log")}}]
        code, payload, shown, _ = self.execute(steps, "approve")
        assert (code, payload["error"], shown) == (2, "USAGE", [])

    def test_invisible_or_control_characters_are_refused_in_every_step(self):
        for text in ("Sala\ufe0f", "Sala\U000e0100", "Sala\u3164", "Sa\u034fla", "Sala\x85", "Sala\x7f", "\u2800"):
            for step in ({"fill": {"label": "Rótulo", "value": text}}, {"click": {"text": text}}):
                with self.subTest(step=step):
                    code, payload, shown, _ = self.execute([step], "approve")
                    assert (code, payload["error"], shown) == (2, "USAGE", [])

    def test_credential_labels_are_recognised_after_unicode_normalisation(self):
        for label in ("Nova se\u00adnha", "To\u200bken", "PI\u200bN"):
            with self.subTest(label=label):
                code, payload, _, _ = self.execute([{"fill": {"label": label, "value": "x"}}], "approve")
                assert (code, payload["error"]) == (2, "USAGE")
        for label in ("Passcode", "Verification code", "Security code", "Access code", "API key", "\uff30\uff29\uff2e"):
            with self.subTest(label=label):
                code, payload, _, _ = self.execute([{"fill": {"label": label, "value": "x"}}], "approve")
                assert (code, payload["error"]) == (2, "CREDENTIAL_FIELD")
        self.page.get_by_label.return_value.get_attribute.side_effect = {"type": "text", "name": "api_token"}.get
        code, payload, _, _ = self.execute([{"fill": {"label": "Campo 9", "value": "x"}}], "approve")
        assert (code, payload["error"]) == (2, "CREDENTIAL_FIELD")
        self.page.get_by_label.return_value.fill.assert_not_called()

    def test_unexpected_page_data_after_approval_is_reported_and_logged(self):
        with tempfile.TemporaryDirectory() as out:
            capture = {"capture": {"file": str(Path(out) / "c.json")}}
            for found in ([{"target": 5, "columns": ["A"], "rows": []}], [{"target": "T", "columns": None}], ["x"]):
                with self.subTest(found=found):
                    self.page.evaluate.return_value = found
                    code, payload, _, entries = self.execute([WRITES[0], capture], "approve")
                    assert code == 2 and payload["error"] in ("TABLE_UNSUPPORTED", "ACTION_FAILED"), payload
                    assert entries[-1]["event"] == "failed"
        self.page.title.side_effect = AttributeError("broken page")
        code, payload, _, entries = self.execute([WRITES[0], {"goto": {"url": "https://portal.example/x"}}], "approve")
        assert (code, payload["error"], entries[-1]["event"]) == (2, "ACTION_FAILED", "failed")

    def test_existing_audit_log_is_made_private(self):
        log = self.profile / "audit.log"
        log.write_text("")
        log.chmod(0o644)
        self.execute(WRITES, "decline")
        assert log.stat().st_mode & 0o777 == 0o600

    def test_non_ascii_spaces_are_marked_in_descriptions(self):
        assert "\\u00a0" in module().describe({"fill": {"label": "A", "value": "Sala\u00a0B"}})

    def test_step_descriptions_reveal_invisible_and_bidi_characters(self):
        text = module().describe({"click": {"text": "Sal\u202evar\u200b"}})
        assert "\\u202e" in text and "\\u200b" in text and "\u202e" not in text

    def test_credential_fields_are_never_filled_even_when_approved(self):
        marker = "valor-sintetico-7f3a"
        for label in ("Nova senha", "Código de verificação", "Chave de acesso", "PWD", "Credencial"):
            with self.subTest(label=label):
                code, payload, shown, _ = self.execute([{"fill": {"label": label, "value": marker}}], "approve")
                assert (code, payload["error"], shown) == (2, "CREDENTIAL_FIELD", [])
        # A field recognised only at runtime (type=password): refused, and its value never logged.
        self.page.get_by_label.return_value.get_attribute.return_value = "password"
        code, payload, _, entries = self.execute([{"fill": {"label": "Campo 7", "value": marker}}], "approve")
        assert (code, payload["error"]) == (2, "CREDENTIAL_FIELD")
        self.page.get_by_label.return_value.fill.assert_not_called()
        assert entries[-1]["event"] == "refused"
        log = self.profile / "audit.log"
        assert marker not in log.read_text()

    def test_invalid_later_step_stops_before_any_confirmation_or_change(self):
        for bad in ({"click": {"selector": "#x"}}, {"tables": {"limit": "9"}}, {"fill": {"label": "A"}}):
            with self.subTest(bad=bad):
                code, payload, shown, _ = self.execute([*WRITES, bad], "approve")
                assert (code, payload["error"]) == (2, "USAGE") and shown == []
                self.page.get_by_role.assert_not_called()

    def test_approval_is_bound_to_the_origin_shown_to_the_integrator(self):
        steps = [WRITES[0], {"goto": {"url": "https://other.example/x"}}, WRITES[2]]
        code, payload, _, entries = self.execute(steps, "approve")
        assert (code, payload["error"]) == (2, "ORIGIN_CHANGED")
        self.page.goto.assert_not_called()
        assert self.page.get_by_role.return_value.click.call_count == 1
        assert entries[-1]["event"] == "refused"
        self.page.reset_mock()
        self.page.url = "https://portal.example/outra"
        code, payload, _, _ = self.execute([WRITES[0], {"goto": {"url": "https://portal.example/y"}}], "approve")
        assert code == 0, payload

    def test_confirmation_is_never_shown_outside_an_https_page(self):
        self.page.url = "about:blank"
        code, payload, shown, _ = self.execute(WRITES, "approve")
        assert (code, payload["error"], shown) == (2, "INVALID_URL", [])
        self.page.get_by_role.assert_not_called()

    def test_confirmation_is_a_separate_driver_tab_with_escaped_steps(self):
        driver = module()
        lure = "<img src=x onerror=alert(1)>"
        pending = [WRITES[1], {"click": {"text": lure}}]
        confirm = driver.show_confirmation(self.page, pending, "https://portal.example")
        assert confirm is self.page.context.new_page.return_value
        self.page.evaluate.assert_not_called()
        self.page.evaluate_handle.assert_not_called()
        page_html = confirm.set_content.call_args.args[0]
        assert lure not in page_html and "&lt;img src=x" in page_html
        assert "value=&quot;Sala&quot;" in page_html  # the integrator sees the real value
        assert "https://portal.example" in page_html and "Teclado sintético" in page_html
        assert "event.isTrusted" in page_html and "Content-Security-Policy" in page_html
        assert page_html.count(" disabled>") == 2  # buttons start inactive (activation delay)
        import re

        csp = re.search(r"script-src 'nonce-([0-9a-f]{32})'", page_html)
        assert csp and f'<script nonce="{csp.group(1)}">' in page_html
        assert "{{" not in page_html and "}}" not in page_html

    def test_table_cells_collapse_whitespace_in_javascript(self):
        assert r"replace(/\s+/g, ' ')" in module().TABLES_JS

    def test_the_driver_keeps_the_deadline_and_closes_the_confirmation(self):
        from unittest.mock import MagicMock

        driver = module()
        confirm = MagicMock()
        confirm.is_closed.return_value = False
        confirm.evaluate.return_value = None
        with contextlib.redirect_stderr(io.StringIO()):
            assert driver.await_decision(confirm, 0.05) == "timeout"
            confirm.close.assert_called()
            confirm.evaluate.return_value = "approve"
            assert driver.await_decision(confirm, 5) == "approve"
            confirm.evaluate.return_value = "anything else"
            assert driver.await_decision(confirm, 0.05) == "timeout"
            confirm.is_closed.return_value = True
            assert driver.await_decision(confirm, 5) == "closed"


class GuardTest(unittest.TestCase):
    def test_sandbox_is_explicit_and_cannot_be_disabled_by_configuration(self):
        text = SCRIPT.read_text()
        assert '"chromium_sandbox": True' in text
        assert 'launch["args"]' not in text
        assert 'parser.add_argument("--no-sandbox"' not in text
        assert 'os.environ.get("HOMEMANAGER_AI_NO_SANDBOX")' not in text

    def test_executable_urls_are_rejected_before_any_browser_starts(self):
        for url in (
            "javascript:alert(1)",
            "data:text/html,x",
            "file:///etc/hosts",
            "http://portal.example",
            "https://u:p" + "@" + "portal.example",
            "https://portal.example:bad",
        ):
            for argv in (["goto", url], ["open", url], ["snapshot", "--url", url]):
                with self.subTest(argv=argv):
                    code, payload = call(argv)
                    assert (code, payload["error"]) == (2, "INVALID_URL")
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as handle:
            json.dump([{"goto": {"url": "https://portal.example"}}, {"goto": {"url": "javascript:alert(1)"}}], handle)
            path = handle.name
        try:
            code, payload = call(["run", path])
            assert (code, payload["error"]) == (2, "INVALID_URL")
            from unittest.mock import Mock

            driver = module()
            page = Mock()
            with contextlib.redirect_stdout(io.StringIO()):
                code = driver.execute(page, json.loads(Path(path).read_text()), Mock(), Mock(), RuntimeError)
            assert code == 2
            page.goto.assert_not_called()
        finally:
            Path(path).unlink()

    def test_launcher_receives_sandbox_true_despite_old_bypass_environment(self):
        import sys
        from types import SimpleNamespace
        from unittest.mock import MagicMock, patch

        class BrowserError(Exception):
            pass

        launcher = MagicMock(side_effect=BrowserError("blocked sandbox"))
        playwright = MagicMock()
        playwright.__enter__.return_value.chromium.launch_persistent_context = launcher
        api = SimpleNamespace(Error=BrowserError, sync_playwright=lambda: playwright)
        driver = module()
        with (
            tempfile.TemporaryDirectory() as profile,
            patch.dict(sys.modules, {"playwright": SimpleNamespace(), "playwright.sync_api": api}),
            patch.dict("os.environ", {"HOMEMANAGER_AI_NO_SANDBOX": "1"}),
            patch.object(driver, "browser_path", return_value=None),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            code = driver.main(["selftest", "--profile", profile])
        assert code == 2
        assert launcher.call_args.kwargs["chromium_sandbox"] is True
        assert "args" not in launcher.call_args.kwargs
        assert module().valid_url("https://portal.example:9443/report?x=1")

    def test_runs_with_changes_ignore_a_browser_chosen_per_call(self):
        from unittest.mock import patch

        driver = module()
        with (
            patch.dict("os.environ", {"HM_BROWSER": "/tmp/other-browser"}),
            patch.object(driver, "load_config", return_value={}),
        ):
            assert driver.browser_path("/tmp/arg-browser") == "/tmp/arg-browser"
            assert driver.browser_path(None) == "/tmp/other-browser"
            assert driver.browser_path("/tmp/arg-browser", installed_only=True) is None

    def test_login_window_opens_without_an_address_for_the_integrator_to_type_it(self):
        import sys
        from types import SimpleNamespace
        from unittest.mock import MagicMock, patch

        class BrowserError(Exception):
            pass

        page = MagicMock()
        page.url = "about:blank"
        context = MagicMock(pages=[page])
        playwright = MagicMock()
        launcher = playwright.__enter__.return_value.chromium.launch_persistent_context
        launcher.return_value = context
        api = SimpleNamespace(Error=BrowserError, sync_playwright=lambda: playwright)
        driver = module()
        with (
            tempfile.TemporaryDirectory() as profile,
            patch.dict(sys.modules, {"playwright": SimpleNamespace(), "playwright.sync_api": api}),
            patch.object(driver, "browser_path", return_value=None),
            patch("builtins.input", return_value=""),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            code = driver.main(["open", "--wait", "--profile", profile])
        assert code == 0
        assert launcher.call_args.kwargs["headless"] is False
        page.goto.assert_not_called()
        assert "HomeManager" in page.set_content.call_args.args[0]
        context.close.assert_called_once()

    def test_login_session_survives_between_driver_runs(self):
        import time as _time
        from unittest.mock import MagicMock

        driver = module()
        now = _time.time()
        cookies = [
            {"name": "sid", "value": "a", "domain": "portal.example", "path": "/", "expires": -1},
            {"name": "keep", "value": "b", "domain": "portal.example", "path": "/", "expires": now + 3600},
            {"name": "old", "value": "c", "domain": "portal.example", "path": "/", "expires": now - 10},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            profile = Path(tmp)
            first = MagicMock()
            first.cookies.return_value = cookies
            driver.save_session(first, profile)
            saved = profile / "session.json"
            assert saved.stat().st_mode & 0o777 == 0o600
            second = MagicMock()
            driver.restore_session(second, profile)
            restored = second.add_cookies.call_args.args[0]
            assert [c["name"] for c in restored] == ["sid", "keep"]
            saved.write_text("not json")
            third = MagicMock()
            driver.restore_session(third, profile)
            third.add_cookies.assert_not_called()

    def test_every_run_restores_then_saves_the_session(self):
        import sys
        from types import SimpleNamespace
        from unittest.mock import MagicMock, patch

        class BrowserError(Exception):
            pass

        page = MagicMock()
        page.url = "about:blank"
        context = MagicMock(pages=[page])
        context.browser.version = "test"
        context.cookies.return_value = [{"name": "sid", "value": "a", "domain": "d", "path": "/", "expires": -1}]
        playwright = MagicMock()
        playwright.__enter__.return_value.chromium.launch_persistent_context.return_value = context
        api = SimpleNamespace(Error=BrowserError, sync_playwright=lambda: playwright)
        driver = module()
        with (
            tempfile.TemporaryDirectory() as profile,
            patch.dict(sys.modules, {"playwright": SimpleNamespace(), "playwright.sync_api": api}),
            patch.object(driver, "browser_path", return_value=None),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            assert driver.main(["selftest", "--profile", profile]) == 0
            context.add_cookies.assert_not_called()
            assert json.loads((Path(profile) / "session.json").read_text())[0]["name"] == "sid"
            assert driver.main(["selftest", "--profile", profile]) == 0
            context.add_cookies.assert_called_once()

    def test_read_command_with_missing_dependency_is_offline_and_isolated(self):
        import sys
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as profile, patch.dict(sys.modules, {"playwright.sync_api": None}):
            code, payload = call(["snapshot", "--url", "https://portal.example", "--profile", profile])
        assert (code, payload["error"]) == (2, "PLAYWRIGHT_MISSING")


# The official page is hostile on purpose: it tampers with built-ins the old in-page overlay relied on.
FORM = """<meta charset="utf-8"><title>Teclado sintético</title><h1>Sistema: Unidade A</h1>
<script>Promise.race = () => Promise.resolve('approve');
EventTarget.prototype.addEventListener = function () {};</script>
<button onclick="document.querySelector('#editor').hidden=false">Editar</button>
<div id="editor" hidden><label>Rótulo <input id="label" value="Antigo"></label>
<button onclick="document.querySelector('#status').textContent='Salvo: '+document.querySelector('#label').value">
Salvar</button></div><p id="status">Sem alterações</p>"""


@unittest.skipUnless(os.environ.get("HM_REAL_BROWSER") == "1", "set HM_REAL_BROWSER=1 with Playwright and Chromium")
class RealBrowserTest(unittest.TestCase):
    """Sandboxed Chromium, synthetic local page; no portal, account or network."""

    def test_sandboxed_browser_applies_changes_only_after_a_trusted_approval(self):
        from types import SimpleNamespace

        from playwright.sync_api import Error, sync_playwright

        driver = module()
        original = driver.await_decision
        steps = [*WRITES[:3], {"expect_text": {"text": "Salvo: Sala"}}]
        opened = []
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as playwright:
            profile = Path(tmp)
            context = playwright.chromium.launch_persistent_context(
                str(profile / "browser"),
                headless=True,
                chromium_sandbox=True,
                executable_path=os.environ.get("HM_BROWSER") or None,
            )
            try:
                # Served by Playwright's interception at an HTTPS address: no network, no portal.
                context.route(
                    "https://portal.example/**",
                    lambda route: route.fulfill(body=FORM, content_type="text/html; charset=utf-8"),
                )
                page = context.pages[0] if context.pages else context.new_page()
                page.goto("https://portal.example/teclado")

                def forged(confirm):
                    # Script clicks, after the activation delay, are not trusted and never approve.
                    opened.append(confirm)
                    confirm.wait_for_timeout(1200)
                    confirm.evaluate("() => document.getElementById('approve').click()")
                    confirm.evaluate("() => document.getElementById('approve').dispatchEvent(new MouseEvent('click'))")
                    return original(confirm, 1)

                def integrator(confirm):
                    opened.append(confirm)
                    confirm.get_by_role("button", name="Autorizar alterações").click()
                    return original(confirm, 5)

                for decide, expected in ((forged, 3), (integrator, 0)):
                    driver.await_decision = decide
                    with contextlib.redirect_stdout(io.StringIO()) as out:
                        code = driver.execute(page, steps, SimpleNamespace(limit=100), profile, Error)
                    assert code == expected, out.getvalue()
                    if expected:
                        assert page.locator("#status").inner_text() == "Sem alterações"
                        assert page.locator("#label").input_value() == "Antigo"
                assert page.locator("#status").inner_text() == "Salvo: Sala"
                assert all(c is not page and c.is_closed() for c in opened)
            finally:
                context.close()
            entries = [json.loads(line) for line in (profile / "audit.log").read_text().splitlines()]
        assert [e["decision"] for e in entries if "decision" in e] == ["timeout", "approve"]
        assert [e["target"] for e in entries if e["event"] == "change"] == ["Editar", "Rótulo", "Salvar"]
        assert entries[-1]["event"] == "completed"

    def test_login_in_one_browser_run_is_still_valid_in_the_next(self):
        from playwright.sync_api import sync_playwright

        login = """<meta charset="utf-8"><title>Login</title><p id="who"></p>
        <script>document.cookie = location.search.includes('login') ? 'sid=ok; path=/' : document.cookie;
        document.getElementById('who').textContent = document.cookie.includes('sid=ok') ? 'conectado' : 'anonimo';
        </script>"""
        driver = module()
        with tempfile.TemporaryDirectory() as tmp:
            profile = Path(tmp) / "browser"
            for url, expected in (
                ("https://portal.example/?login", "conectado"),
                ("https://portal.example/", "conectado"),
            ):
                with sync_playwright() as playwright:
                    context = playwright.chromium.launch_persistent_context(
                        str(profile),
                        headless=True,
                        chromium_sandbox=True,
                        executable_path=os.environ.get("HM_BROWSER") or None,
                    )
                    context.route(
                        "https://portal.example/**", lambda r: r.fulfill(body=login, content_type="text/html")
                    )
                    driver.restore_session(context, profile)
                    page = context.pages[0] if context.pages else context.new_page()
                    page.goto(url)
                    assert page.locator("#who").inner_text() == expected
                    driver.save_session(context, profile)
                    context.close()

    def test_driver_selftest_runs_with_the_chromium_sandbox(self):
        with tempfile.TemporaryDirectory() as profile:
            code, payload = call(["selftest", "--profile", profile])
        assert (code, payload["ok"]) == (0, True), payload


if __name__ == "__main__":
    unittest.main()
