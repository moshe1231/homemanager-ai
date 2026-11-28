"""Offline black-box tests; input represents an integrator's own minimized field notes."""

import csv
import json
import subprocess
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1] / "skills" / "homemanager-ai"
HELPER = SKILL / "scripts" / "field_report.py"
FIELDS = [
    "area",
    "keypad",
    "position",
    "button",
    "module",
    "input",
    "event",
    "icon",
    "before",
    "intended",
    "source",
    "decision",
]
BASE = ["A1", "K3", "2", "7", "M1", "4", "click", "shade", "D1:TOGGLE", "D2:OPEN", "F1", "F2"]


def row(**changes):
    return dict(zip(FIELDS, BASE, strict=True)) | changes


def survey(tmp_path, *rows):
    path = tmp_path / "field notes.csv"
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, delimiter=";")
        writer.writeheader()
        writer.writerows(rows)
    return path


def run(*args):
    assert HELPER.is_file(), "missing local field report helper"
    return subprocess.run([sys.executable, "-ISB", str(HELPER), *args], capture_output=True, timeout=5, check=False)


def report(*args):
    result = run(*args)
    assert result.returncode == 0, result.stderr
    assert not result.stderr
    return json.loads(result.stdout)


def test_report_is_derived_only_from_the_supplied_rows(tmp_path):
    path = survey(tmp_path, row(), row(event="hold", before="D1:OFF|D3:OFF", intended="?", decision="?"))
    initial = path.read_bytes()
    result = report(path)
    assert result["source_kind"] == "integrator_csv"
    assert result["scope"] == "supplied_rows_only"
    assert result["inventory"] == {
        "areas": ["A1"],
        "keypads": ["K3"],
        "modules": ["M1"],
        "referenced_devices": ["D1", "D2", "D3"],
        "buttons": 1,
        "mapped_inputs": 1,
        "mapped_events": 2,
        "records": 2,
    }
    click, hold = result["records"]
    assert (click["position"], click["button"], click["input"]) == ("2", "7", "4")
    assert (click["before"], click["intended"], click["assessment"]) == ("D1:TOGGLE", "D2:OPEN", "replace")
    assert (click["source"], click["decision"]) == ("F1", "F2")
    assert (hold["before"], hold["assessment"]) == ("D1:OFF|D3:OFF", "preserve")
    assert result["preserved_records"] == [2]
    assert result["pending_records"] == []
    assert path.read_bytes() == initial
    assert report(path) == result


def test_isolates_ambiguous_links_without_repairing_or_losing_independent_events(tmp_path):
    path = survey(
        tmp_path,
        row(),
        row(keypad="K1", event="hold"),  # shared input, even across gestures
        row(keypad="K2", module="?", input="?", position="?"),
        row(keypad="K4", input="3"),
        row(keypad="K4", input="3"),  # duplicate event
        row(keypad="K5", input="8", before="-"),
    )
    result = report(path)
    assert result["pending_records"] == [1, 2, 3, 4, 5]
    assert [r["assessment"] for r in result["records"]] == ["pending"] * 5 + ["create"]
    assert "shared_input" in result["records"][0]["issues"]
    assert "unmapped_input" in result["records"][2]["issues"]
    assert "unknown_position" in result["records"][2]["issues"]
    assert "duplicate_gesture" in result["records"][3]["issues"]
    assert result["unreported_gestures"][0] == {"keypad": "K1", "button": "7", "event": "click"}


def test_contradictory_mapping_or_position_is_never_resolved_by_row_order(tmp_path):
    path = survey(tmp_path, row(), row(event="hold", input="3"), row(button="5", input="8"))
    records = report(path)["records"]
    assert all(r["assessment"] == "pending" for r in records)
    assert "inconsistent_button" in records[0]["issues"]
    assert "position_collision" in records[2]["issues"]


def test_ordered_diff_empty_unknown_and_unchanged_are_distinct(tmp_path):
    path = survey(
        tmp_path,
        row(before="D1:ON|D2:OFF", intended="D2:OFF|D1:ON"),
        row(keypad="K2", input="5", intended="-"),
        row(keypad="K1", input="6", intended="D1:TOGGLE"),
        row(keypad="K4", input="8", before="?"),
        row(keypad="K5", input="9", decision="?"),
    )
    result = report(path)
    assert [r["assessment"] for r in result["records"]] == ["replace", "remove", "maintain", "pending", "pending"]
    assert result["preserved_records"] == [3]
    assert "unknown_before" in result["records"][3]["issues"]
    assert "missing_decision_source" in result["records"][4]["issues"]


def refused(path):
    result = run(path)
    assert result.returncode == 2
    assert not result.stdout, "no partial report on malformed input"
    assert b"INVALID_SURVEY" in result.stderr
    assert b"PRIVATE-MARKER" not in result.stderr
    assert b"Traceback" not in result.stderr


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("keypad", "PRIVATE-MARKER"),
        ("icon", "=PRIVATE-MARKER()"),
        ("event", "Click"),
        ("source", "?"),
        ("position", "02"),
        ("intended", "D1:MOVE"),
        ("before", "D1:ON||D2:OFF"),
        ("decision", "F0001"),
    ],
)
def test_rejects_out_of_contract_values_without_echo(tmp_path, field, value):
    refused(survey(tmp_path, row(**{field: value})))


@pytest.mark.parametrize(
    "payload",
    [
        b"",
        b"x;PRIVATE-MARKER\n1;2\n",
        b"\xff",
        (";".join(FIELDS) + "\n").encode(),  # no records, not an empty installation
        (";".join(FIELDS) + "\n" + ";".join(BASE) + ";PRIVATE-MARKER\n").encode(),
        (";".join(FIELDS) + "\n" + ";".join(BASE[:-1]) + "\n").encode(),
        b"a" * (1024 * 1024 + 1),
    ],
)
def test_refuses_invalid_structure_size_and_encoding(tmp_path, payload):
    path = tmp_path / "PRIVATE-MARKER.csv"
    path.write_bytes(payload)
    refused(path)


def test_requires_readable_regular_file(tmp_path):
    refused(tmp_path / "PRIVATE-MARKER-missing.csv")
    refused(tmp_path)


def test_bundled_example_is_labeled_and_works_from_another_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    result = report("--example")
    assert result["source_kind"] == "bundled_example"
    assert result == report(SKILL / "examples/survey.csv")
    assert result["limits"] == ["not_live_readback", "not_field_verification", "not_an_executable_plan"]
    assert [r["assessment"] for r in result["records"]] == [
        "preserve",
        "preserve",
        "replace",
        "create",
        "pending",
        "pending",
        "pending",
    ]
    assert result["preserved_records"] == [1, 2]
    assert result["pending_records"] == [5, 6, 7]
    assert not list(tmp_path.iterdir())


def test_never_falls_back_to_demo_or_echoes_cli_values():
    for args in [(), ("--example", "PRIVATE-MARKER"), ("--PRIVATE-MARKER",)]:
        result = run(*args)
        assert result.returncode == 2
        assert not result.stdout and b"PRIVATE-MARKER" not in result.stderr


def test_native_skill_includes_working_paths_for_standalone_use():
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    for asset in ("references/field-guide.md", "examples/survey.csv", "scripts/field_report.py"):
        assert asset in text and (SKILL / asset).is_file()
    for client_home in (".agents/skills", "CLAUDE_CONFIG_DIR", "HERMES_HOME"):
        assert client_home in text
