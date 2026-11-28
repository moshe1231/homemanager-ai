"""Offline checks with invented DOM capture data only."""

import hashlib
import io
import json
import runpy
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "homemanager-ai" / "scripts" / "compare_reads.py"
MAIN = runpy.run_path(str(SCRIPT))["main"]


def capture():
    return {
        "schema": 1,
        "source": "visible-table",
        "origin": "https://portal.example:9443",
        "target": "Tabela fictícia",
        "columns": ["Entrada", "Evento", "Texto", "Ícone"],
        "rows": [["A", "clique", "Off", "Lua"], ["A", "longo", "On", "Sol"]],
        "captured_at": "2024-02-29T23:59:59.999Z",
        "capture_id": "f84a3744-aa8b-49a6-b160-671689a245ba",
    }


class CompareReadsTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def save(self, name, value):
        path = self.root / name
        path.write_bytes(json.dumps(value, ensure_ascii=False, indent=2).encode("utf-8") + b"\n")
        return path

    def cli(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = MAIN(list(map(str, args)))
        return subprocess.CompletedProcess(args, code, stdout.getvalue(), stderr.getvalue())

    def inputs(self):
        before = capture()
        before_path = self.save("before.json", before)
        after = capture()
        after.update(capture_id="9e71eab8-7644-43db-88ad-5ef7207b3dbd", captured_at="2024-03-01T00:00:00.000Z")
        after["rows"][0][2] = "On"
        after["rows"].reverse()  # Order of visible rows is not their identity.
        plan = {
            "schema": 1,
            "before_sha256": hashlib.sha256(before_path.read_bytes()).hexdigest(),
            "key_columns": ["Entrada", "Evento"],
            "changes": [{"key": ["A", "clique"], "column": "Texto", "before": "Off", "after": "On"}],
        }
        return before_path, after, plan

    def compare(self, before_path, after, plan):
        return self.cli("compare", before_path, self.save("after.json", after), self.save("plan.json", plan))

    def test_match_checks_all_visible_cells_by_composite_identity(self):
        result = self.compare(*self.inputs())
        assert result.returncode == 0, result.stderr
        assert json.loads(result.stdout) == {
            "scope": "visible-table",
            "status": "match",
            "planned_cells": 1,
            "preserved_cells": 7,
        }

    def test_reports_missing_and_unplanned_changes_even_on_the_target_row(self):
        before, after, plan = self.inputs()
        after["rows"][1][2] = "Off"  # planned change missing
        after["rows"][1][3] = "private-cell"  # unrelated cell on targeted row
        after["rows"][0][2] = "private-other-row"  # complementary event, visible here
        result = self.compare(before, after, plan)
        assert result.returncode == 1, result.stderr
        assert json.loads(result.stdout) == {
            "scope": "visible-table",
            "status": "drift",
            "wrong_planned_cells": 1,
            "unexpected_cells": 2,
        }
        assert result.stderr == ""

    def test_inventory_hashes_exact_file_bytes_and_exposes_only_counts(self):
        path = self.save("before.json", capture())
        result = subprocess.run(
            [sys.executable, "-IB", str(SCRIPT), "inventory", str(path)],
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
        assert result.returncode == 0, result.stderr
        assert json.loads(result.stdout) == {
            "scope": "visible-table",
            "rows": 2,
            "columns": 4,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
        assert result.stderr == ""

    def assert_invalid(self, result, reason=None):
        assert result.returncode == 2
        assert result.stdout == ""
        assert result.stderr.strip()
        assert len(result.stderr.splitlines()) == 1
        assert "PRIVATE" not in result.stderr
        assert str(self.root) not in result.stderr
        if reason:
            assert reason in result.stderr

    def test_binds_to_original_bytes_even_when_values_are_unchanged(self):
        before, after, plan = self.inputs()
        before.write_bytes(before.read_bytes().rstrip())
        self.assert_invalid(self.compare(before, after, plan), "digest")

    def test_rejects_different_evidence_and_nonindependent_readings(self):
        before, after, plan = self.inputs()
        for field, value in [
            ("origin", "https://other.example"),
            ("target", "PRIVATE-other"),
            ("columns", ["Evento", "Entrada", "Texto", "Ícone"]),
            ("capture_id", capture()["capture_id"].upper()),
            ("captured_at", capture()["captured_at"]),
            ("captured_at", "2024-01-01T00:00:00.000Z"),
        ]:
            with self.subTest(field=field, value=value):
                self.assert_invalid(self.compare(before, dict(after, **{field: value}), plan))

    def test_added_missing_and_changed_keys_are_drift_not_operations(self):
        before, after, plan = self.inputs()
        for rows, missing, added in [
            ([], 2, 0),
            (after["rows"][:1], 1, 0),
            (after["rows"] + [["B", "clique", "On", "Sol"]], 0, 1),
            ([after["rows"][0], ["B", "clique", "On", "Lua"]], 1, 1),
        ]:
            with self.subTest(missing=missing, added=added):
                result = self.compare(before, dict(after, rows=rows), plan)
                assert result.returncode == 1, result.stderr
                assert json.loads(result.stdout) == {
                    "scope": "visible-table",
                    "status": "drift",
                    "missing_rows": missing,
                    "added_rows": added,
                }

    def test_ambiguous_or_blank_identity_in_either_read(self):
        for when in ("before", "after"):
            for key in (["A", "clique"], ["A", "\t"]):
                with self.subTest(when=when, key=key):
                    before, after, plan = self.inputs()
                    faulty = capture() if when == "before" else after
                    faulty["rows"].append([*key, "PRIVATE-not-identical", "Sol"])
                    if when == "before":
                        self.save(before.name, faulty)
                        plan["before_sha256"] = hashlib.sha256(before.read_bytes()).hexdigest()
                    self.assert_invalid(self.compare(before, after, plan), "identity")

    def test_invalid_or_ambiguous_plans(self):
        before, after, plan = self.inputs()
        edit = plan["changes"][0]
        for delta in [
            {"schema": True},
            {"approved": True},
            {"before_sha256": None},
            {"key_columns": []},
            {"key_columns": ["PRIVATE"]},
            {"key_columns": ["Entrada"]},
            {"key_columns": ["Evento", "Evento"]},
            {"key_columns": [{}]},
            {"changes": {}},
            {"changes": [edit, edit]},
            {"changes": [edit, dict(edit, after="other")]},
            {"changes": [None] * 1001},
        ]:
            with self.subTest(fields=list(delta)):
                self.assert_invalid(self.compare(before, after, dict(plan, **delta)))
        for delta in [
            {"key": ["A"]},
            {"key": ["A", "PRIVATE-unknown-event"]},
            {"key": {"Entrada": "A"}},
            {"column": "Evento"},
            {"column": "PRIVATE-absent"},
            {"column": []},
            {"before": "PRIVATE-wrong"},
            {"after": False},
            {"after": "Off"},
            {"execute": True},
        ]:
            with self.subTest(fields=list(delta)):
                self.assert_invalid(self.compare(before, after, dict(plan, changes=[dict(edit, **delta)])))

    def test_multiple_changes_have_no_sequencing_or_order_dependency(self):
        before, after, plan = self.inputs()
        after["rows"][1][3] = ""
        after["rows"][0][2] = "A>B"
        plan["changes"].extend(
            [
                {"key": ["A", "clique"], "column": "Ícone", "before": "Lua", "after": ""},
                {"key": ["A", "longo"], "column": "Texto", "before": "On", "after": "A>B"},
            ]
        )
        result = self.compare(before, after, plan)
        assert result.returncode == 0, result.stderr
        assert json.loads(result.stdout)["preserved_cells"] == 5
        plan["changes"].reverse()
        assert self.compare(before, after, plan).stdout == result.stdout
        after["rows"][0][2] = "B>A"  # Literal cell content is not a set of actions.
        assert self.compare(before, after, plan).returncode == 1

    def test_preserve_only_accepts_new_read_without_any_delta(self):
        before, after, plan = self.inputs()
        plan["changes"] = []
        assert self.compare(before, after, plan).returncode == 1
        after["rows"][1][2] = "Off"
        result = self.compare(before, after, plan)
        assert result.returncode == 0, result.stderr
        assert json.loads(result.stdout)["preserved_cells"] == 8

    def test_empty_baseline_is_not_evidence_of_preservation(self):
        before, after, plan = self.inputs()
        self.save(before.name, dict(capture(), rows=[]))
        plan.update(changes=[], before_sha256=hashlib.sha256(before.read_bytes()).hexdigest())
        self.assert_invalid(self.compare(before, dict(after, rows=[]), plan), "no baseline rows")

    def test_exact_capture_envelope_types_and_limits(self):
        base = capture()
        for field, value in [
            ("schema", True),
            ("schema", 1.0),
            ("source", "csv"),
            ("PRIVATE-extra", True),
            ("target", " \t"),
            ("target", {}),
            ("rows", {}),
            ("rows", [["A"]]),
            ("rows", [[1, "A", "B", "C"]]),
            ("rows", [base["rows"][0]] * 2),
            ("rows", [["A", "B", "C", "x" * 8193]]),
            ("rows", [[]] * 10001),
            ("columns", []),
            ("columns", [" \n"]),
            ("columns", ["A", "A"]),
            ("columns", [None]),
            ("columns", [str(i) for i in range(129)]),
            ("captured_at", "2023-02-29T00:00:00.000Z"),
            ("captured_at", "2024-02-29T24:00:00.000Z"),
            ("captured_at", "2024-02-29T00:00:00Z"),
            ("captured_at", "2024-02-29T00:00:00.000+00:00"),
            ("capture_id", "f84a3744-aa8b-19a6-b160-671689a245ba"),
            ("capture_id", "f84a3744-aa8b-49a6-0160-671689a245ba"),
        ]:
            with self.subTest(field=field):
                self.assert_invalid(self.cli("inventory", self.save("PRIVATE", dict(base, **{field: value}))))
        for field in base:
            with self.subTest(missing=field):
                partial = {k: v for k, v in base.items() if k != field}
                self.assert_invalid(self.cli("inventory", self.save("PRIVATE", partial)))

    def test_https_origin_is_already_canonical_not_a_location_to_visit(self):
        for origin in [
            "http://portal.example",
            "HTTPS://portal.example",
            "https://PORTAL.example",
            "https://portal.example/",
            "https://***@portal.example",
            "https://portal.example:443",
            "https://portal.example:0443",
            "https://portal.example:",
            "https://portal.example:65536",
            "https://portal.example?",
            "https://portal.example#",
            "https://portal.example\t",
            "https://a..b",
            "https://127.1",
            "https://0192.1.1.1",
            "https://0x7f000001",
            "https://[0:0:0:0:0:0:0:1]",
            "https://[::1%eth0]",
            "https://a\\b",
        ]:
            with self.subTest(origin=origin):
                self.assert_invalid(
                    self.cli("inventory", self.save("PRIVATE", dict(capture(), origin=origin))), "origin"
                )
        for origin in [
            "https://portal.example",
            "https://192.0.2.10:9443",
            "https://[2001:db8::1]",
            "https://[::ffff:c000:201]",
        ]:
            with self.subTest(origin=origin):
                result = self.cli("inventory", self.save("PRIVATE", dict(capture(), origin=origin)))
                assert result.returncode == 0, result.stderr

    def test_files_json_and_cli_errors_never_echo_input(self):
        path = self.root / "PRIVATE-file"
        self.assert_invalid(self.cli("inventory", path))
        self.assert_invalid(self.cli("inventory", self.root))
        self.assert_invalid(self.cli("PRIVATE-option"))
        for raw in [
            b"PRIVATE;manual;CSV",
            b"\xff",
            b'{"PRIVATE":NaN}',
            b"1" * 6000,
            b"[" * 2000 + b"]" * 2000,
            b" " * (2 * 1024 * 1024 + 1),
            b"[",
            json.dumps(capture()).replace('"Off"', '"\\ud800"').encode(),
            json.dumps(capture()).replace('"schema": 1', '"schema":1,"schema":1').encode(),
        ]:
            path.write_bytes(raw)
            self.assert_invalid(self.cli("inventory", path))
        before, after, plan = self.inputs()
        path.write_bytes(json.dumps(plan).replace('"after": "On"', '"after":"PRIVATE","after":"On"').encode())
        self.assert_invalid(self.cli("compare", before, self.save("after", after), path), "duplicate JSON")


if __name__ == "__main__":
    unittest.main()
