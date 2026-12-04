"""Contract checks for the Playwright driver; no portal, account or network."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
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


class GuardTest(unittest.TestCase):
    def test_write_requires_the_explicit_flag_before_any_browser_starts(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as handle:
            json.dump([{"goto": {"url": "https://portal.example"}}, {"click": {"text": "Salvar"}}], handle)
            path = handle.name
        code, payload = call(["run", path])
        self.assertEqual((code, payload["error"]), (3, "WRITE_NOT_AUTHORIZED"))
        Path(path).unlink()

    def test_flag_does_not_grant_operator_authority(self):
        for command in ("click", "fill", "select", "press"):
            code, payload = call([command, "--allow-write"])
            assert (code, payload["error"]) == (3, "WRITE_NOT_AUTHORIZED")
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as handle:
            json.dump([{"goto": {"url": "https://portal.example"}}, {"click": {"text": "Salvar"}}], handle)
            path = handle.name
        try:
            code, payload = call(["run", path, "--allow-write"])
            assert (code, payload["error"]) == (3, "WRITE_NOT_AUTHORIZED")
        finally:
            Path(path).unlink()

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

    def test_read_command_with_missing_dependency_is_offline_and_isolated(self):
        import sys
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as profile, patch.dict(sys.modules, {"playwright.sync_api": None}):
            code, payload = call(["snapshot", "--url", "https://portal.example", "--profile", profile])
        assert (code, payload["error"]) == (2, "PLAYWRIGHT_MISSING")


if __name__ == "__main__":
    unittest.main()
