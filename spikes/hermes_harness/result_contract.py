"""Run-local evidence contract shared by the shell driver and its pytest consumer."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

EXPECTED = {
    "bl104": ("bl104_bl106.json",),
    "bl105": ("bl105.json", "bl105_dispatcher.json"),
    "bl106": ("bl104_bl106.json",),
    "all": ("bl105.json", "bl105_dispatcher.json", "bl104_bl106.json"),
}


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate JSON key")
        out[key] = value
    return out


def _invalid_constant(value: str) -> None:
    raise ValueError("invalid JSON numeric constant")


def strict_json(path: Path) -> Any:
    return json.loads(
        path.read_text(encoding="utf-8"), object_pairs_hook=_unique_object, parse_constant=_invalid_constant
    )


def validate_results(directory: Path, run_id: str, target: str) -> dict[str, Any]:
    """Require every artifact, valid JSON and the exact producer run/target/file identity."""
    expected = EXPECTED[target]
    if {p.name for p in directory.glob("*.json")} - {"manifest.json"} != set(expected):
        raise ValueError("unexpected or missing result files")
    out = {}
    for name in expected:
        path = directory / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"missing or non-regular result: {name}")
        doc = strict_json(path)
        if not isinstance(doc, dict) or doc.get("_provenance") != {
            "run_id": run_id,
            "target": target,
            "artifact": name,
        }:
            raise ValueError(f"invalid run provenance: {name}")
        out[name] = doc
    return out


def finalize(directory: Path, run_id: str, target: str) -> None:
    validate_results(directory, run_id, target)
    manifest = {
        "run_id": run_id,
        "target": target,
        "files": {name: hashlib.sha256((directory / name).read_bytes()).hexdigest() for name in EXPECTED[target]},
    }
    with (directory / "manifest.json").open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, indent=2, sort_keys=True)
        stream.write("\n")


def load_results(directory: Path, run_id: str, target: str = "all") -> dict[str, Any]:
    """No fallback to checked-in artifacts; only a completed run matching the caller's ID."""
    manifest = strict_json(directory / "manifest.json")
    expected = {
        "run_id": run_id,
        "target": target,
        "files": {name: hashlib.sha256((directory / name).read_bytes()).hexdigest() for name in EXPECTED[target]},
    }
    if manifest != expected:
        raise ValueError("invalid run manifest or artifact digest")
    return validate_results(directory, run_id, target)


if __name__ == "__main__":
    if sys.argv[1] == "--check-only":
        validate_results(Path(sys.argv[2]), sys.argv[3], sys.argv[4])
    else:
        finalize(Path(sys.argv[1]), sys.argv[2], sys.argv[3])
