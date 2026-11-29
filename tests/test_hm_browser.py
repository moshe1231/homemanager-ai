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

    def test_read_commands_never_take_the_write_flag(self):
        code, payload = call(["snapshot", "--url", "https://portal.example"])
        self.assertIn(code, (2, 3))
        self.assertFalse(payload["ok"])


if __name__ == "__main__":
    unittest.main()
