#!/usr/bin/env python3
"""Deterministic synthetic contract vectors to compare the two CI Python runtimes (SP01-R09)."""

from __future__ import annotations

import json

from hermes_homemanager.domain import Action, ActionList, EffectClass, Level, Operation, OperationKind, ProgrammingPlan
from hermes_homemanager.domain.canonical import canonical_json, sha256_hex
from hermes_homemanager.domain.schemas import schema_documents
from hermes_homemanager.domain.snapshot import SystemSnapshot
from hermes_homemanager.fixtures import generate_system


def vectors() -> dict[str, object]:
    inv, state = generate_system(101, letter="A")
    snap = SystemSnapshot.build(inv.system, 1_800_000_000, state)
    key = inv.key_events()[0]
    before = state.get(key, ActionList())
    device = inv.devices[0]
    intended = (
        ActionList()
        if not before.is_empty
        else ActionList(
            actions=(
                Action(
                    device_id=device.device_id,
                    environment_id=device.environment_id,
                    action_code=device.allowed_actions[0],
                ),
            )
        )
    )
    operation = Operation(
        op_id="op-vector",
        operation="keyevent.actions.replace",
        effect_class=EffectClass.CONFIG_WRITE,
        kind=OperationKind.REMOVE if not before.is_empty else OperationKind.CREATE,
        key_event=key,
        expected_before=before,
        intended=intended,
        lot="lot-vector",
    )
    plan = ProgrammingPlan(
        plan_id="plan-vector",
        target=inv.system,
        level=Level.L2,
        reference_snapshot_digest=snap.digest,
        operations=(operation,),
        lots=("lot-vector",),
        pilot_op_id=operation.op_id,
        created_by="operator-vector",
    )
    unicode_doc = {"\ue000": "e\u0301", "\U00010000": "é", "\r": "\U0001f600"}
    return {
        "unicode_json": canonical_json(unicode_doc),
        "unicode_digest": sha256_hex(unicode_doc),
        "plan_hash": plan.plan_hash,
        "scope_digest": plan.scope_digest,
        "snapshot_digest": snap.digest,
        "identity_digest": inv.system.digest,
        "schemas_digest": sha256_hex(schema_documents()),
    }


if __name__ == "__main__":
    print(json.dumps(vectors(), ensure_ascii=False, sort_keys=True))
