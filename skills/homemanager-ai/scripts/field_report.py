"""Summarize integrator-provided, pseudonymous observations. No product runtime required."""

import argparse
import csv
import io
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

MAX_BYTES = 1024 * 1024
NUMBER = r"[1-9][0-9]{0,3}"
ACTION = rf"D{NUMBER}:(?:ON|OFF|TOGGLE|OPEN|CLOSE|STOP|PLAY|PAUSE|RESUME)"
SEQUENCE = rf"\?|-|{ACTION}(?:\|{ACTION})*"
FORM = {
    "area": rf"\?|A{NUMBER}",
    "keypad": rf"K{NUMBER}",
    "position": rf"\?|{NUMBER}",
    "button": NUMBER,
    "module": rf"\?|M{NUMBER}",
    "input": rf"\?|{NUMBER}",
    "event": r"click|hold",
    "icon": r"\?|light|shade|climate|media|scene|power|other",
    "before": SEQUENCE,
    "intended": SEQUENCE,
    "source": rf"F{NUMBER}",
    "decision": rf"\?|F{NUMBER}",
}


class InvalidSurvey(ValueError):
    """Safe diagnostic; never include input values or a private filename."""


def read_survey(path):
    if not path.is_file():
        raise InvalidSurvey("expected a regular local file")
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise InvalidSurvey("file exceeds 1 MiB")
    reader = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), delimiter=";", strict=True)
    if next(reader, None) != list(FORM):
        raise InvalidSurvey("unexpected header")
    rows = []
    for number, values in enumerate(reader, 1):
        if len(values) != len(FORM):
            raise InvalidSurvey(f"record {number}: wrong column count")
        row = {key: values[i] for i, key in enumerate(FORM)}
        for key, pattern in FORM.items():
            if not re.fullmatch(pattern, row[key]):
                raise InvalidSurvey(f"record {number}: invalid field {key}")
        rows.append(row)
    if not rows:
        raise InvalidSurvey("no records supplied")
    return rows


def assess(row, issues):
    before, intended = row["before"], row["intended"]
    if issues:
        return "pending"
    if intended == "?":
        return "preserve"
    if before == intended:
        return "maintain"
    if before == "-":
        return "create"
    return "remove" if intended == "-" else "replace"


def reconcile(rows):
    gestures, signatures, positions, inputs = (defaultdict(set) for _ in range(4))
    issues = [set() for _ in rows]
    for i, r in enumerate(rows):
        key = r["keypad"], r["button"]
        link = r["module"], r["input"]
        gestures[key, r["event"]].add(i)
        signatures[key].add((r["position"], *link, r["area"], r["icon"]))
        if r["position"] == "?":
            issues[i].add("unknown_position")
        else:
            positions[r["keypad"], r["position"]].add(key)
        if "?" in link:
            issues[i].add("unmapped_input")
        else:
            inputs[link].add(key)
        if r["before"] == "?":
            issues[i].add("unknown_before")
        if r["intended"] != "?" and r["decision"] == "?":
            issues[i].add("missing_decision_source")

    records = []
    for i, r in enumerate(rows):
        key = r["keypad"], r["button"]
        if len(gestures[key, r["event"]]) > 1:
            issues[i].add("duplicate_gesture")
        if len(signatures[key]) > 1:
            issues[i].add("inconsistent_button")
        if len(positions[r["keypad"], r["position"]]) > 1:
            issues[i].add("position_collision")
        if len(inputs[r["module"], r["input"]]) > 1:
            issues[i].add("shared_input")
        records.append(dict(r, record=i + 1, issues=sorted(issues[i]), assessment=assess(r, issues[i])))
    missing = [
        {"keypad": key[0], "button": key[1], "event": event}
        for key in sorted(signatures)
        for event in ("click", "hold")
        if (key, event) not in gestures
    ]
    return records, missing


def build_report(rows, source_kind):
    mapped = [r for r in rows if "?" not in (r["module"], r["input"])]
    devices = {
        action.split(":")[0]
        for r in rows
        for key in ("before", "intended")
        for action in r[key].split("|")
        if action not in {"-", "?"}
    }
    records, missing = reconcile(rows)
    return {
        "source_kind": source_kind,
        "scope": "supplied_rows_only",
        "limits": ["not_live_readback", "not_field_verification", "not_an_executable_plan"],
        "inventory": {
            "areas": sorted({r["area"] for r in rows} - {"?"}),
            "keypads": sorted({r["keypad"] for r in rows}),
            "modules": sorted({r["module"] for r in rows} - {"?"}),
            "referenced_devices": sorted(devices),
            "buttons": len({(r["keypad"], r["button"]) for r in rows}),
            "mapped_inputs": len({(r["module"], r["input"]) for r in mapped}),
            "mapped_events": len({(r["module"], r["input"], r["event"]) for r in mapped}),
            "records": len(records),
        },
        "records": records,
        "unreported_gestures": missing,
        "preserved_records": [r["record"] for r in records if r["assessment"] in {"preserve", "maintain"}],
        "pending_records": [r["record"] for r in records if r["assessment"] == "pending"],
    }


class SurveyParser(argparse.ArgumentParser):
    def error(self, message):
        # argparse's default prints rejected user-provided arguments verbatim.
        super().error("supply one local CSV or --example; see --help")


def main():
    parser = SurveyParser(description=__doc__, allow_abbrev=False)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("csv", nargs="?", type=Path, help="minimized local survey (UTF-8, semicolon-separated)")
    inputs.add_argument("--example", action="store_true", help="read the bundled fictional survey")
    args = parser.parse_args()
    try:
        example = Path(__file__).resolve().parents[1] / "examples" / "survey.csv"
        path = example if args.example else args.csv
        source_kind = "bundled_example" if path.resolve() == example else "integrator_csv"
        result = build_report(read_survey(path), source_kind)
    except InvalidSurvey as exc:
        print(f"INVALID_SURVEY: {exc}", file=sys.stderr)
        return 2
    except (OSError, UnicodeError, csv.Error):
        print("INVALID_SURVEY: unreadable file, invalid UTF-8 or malformed CSV", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    sys.exit(main())
