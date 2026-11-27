#!/usr/bin/env python3
"""Regenerate fixtures/synthetic/systems/*.json from the deterministic generator."""

from __future__ import annotations

import json
from pathlib import Path

from hermes_homemanager.fixtures import generate_system

ROOT = Path(__file__).resolve().parent.parent
SYSTEMS = {"system-a.json": (101, "A"), "system-b.json": (202, "B")}


def render(seed: int, letter: str) -> str:
    inv, state = generate_system(seed, letter=letter)
    doc = {
        "schema": "hhm-synthetic-system/1",
        "seed": seed,
        "inventory": inv.model_dump(mode="json"),
        "state": [
            {"key_event": k.model_dump(mode="json"), "actions": v.model_dump(mode="json")}
            for k, v in sorted(state.items(), key=lambda kv: kv[0].key)
        ],
    }
    return json.dumps(doc, indent=1, ensure_ascii=False, sort_keys=True) + "\n"


def main() -> None:
    out = ROOT / "fixtures" / "synthetic" / "systems"
    out.mkdir(parents=True, exist_ok=True)
    for name, (seed, letter) in SYSTEMS.items():
        (out / name).write_text(render(seed, letter), encoding="utf-8")
        print(f"wrote {out / name}")


if __name__ == "__main__":
    main()
