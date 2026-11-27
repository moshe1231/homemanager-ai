#!/usr/bin/env python3
"""Regenerate schemas/*.json from the pydantic models (BL-103)."""

from __future__ import annotations

import json
from pathlib import Path

from hermes_homemanager.domain.schemas import schema_documents

ROOT = Path(__file__).resolve().parent.parent


def render(doc: dict) -> str:  # type: ignore[type-arg]
    return json.dumps(doc, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def main() -> None:
    out = ROOT / "schemas"
    out.mkdir(exist_ok=True)
    for stem, doc in schema_documents().items():
        (out / f"{stem}.json").write_text(render(doc), encoding="utf-8")
        print(f"wrote schemas/{stem}.json")


if __name__ == "__main__":
    main()
