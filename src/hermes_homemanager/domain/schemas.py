"""Versioned JSON Schemas of the public data contracts (BL-103).

The files under ``schemas/`` are generated from the pydantic models by
``scripts/export_schemas.py`` and checked by a test: a model change that alters a schema
must regenerate the file in the same commit, which makes contract changes visible in review.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from hermes_homemanager.domain.approval import ApprovalRecord
from hermes_homemanager.domain.execution import ExecutionLedger, Lease
from hermes_homemanager.domain.plan import ProgrammingPlan
from hermes_homemanager.domain.snapshot import SystemSnapshot
from hermes_homemanager.domain.system import SystemInventory

__all__ = ["SCHEMA_MODELS", "SCHEMA_VERSION", "schema_documents"]

SCHEMA_VERSION = 1

SCHEMA_MODELS: dict[str, type[BaseModel]] = {
    "programming-plan": ProgrammingPlan,
    "system-snapshot": SystemSnapshot,
    "system-inventory": SystemInventory,
    "approval-record": ApprovalRecord,
    "execution-ledger": ExecutionLedger,
    "lease": Lease,
}


def schema_documents() -> dict[str, dict[str, Any]]:
    """``{file_stem: json_schema}`` with a stable ``$id`` per contract and version."""
    out: dict[str, dict[str, Any]] = {}
    for name, model in SCHEMA_MODELS.items():
        doc = model.model_json_schema(mode="validation")
        doc = {"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": f"hhm:{name}/v{SCHEMA_VERSION}", **doc}
        out[f"{name}.v{SCHEMA_VERSION}"] = doc
    return out
