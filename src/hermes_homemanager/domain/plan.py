"""Programming plan: the exact content an operator approves (ADR-0005, PROGRAMMING-ENGINE §2).

``plan_hash`` is the SHA-256 of the canonical JSON of the whole plan. Any change, however
small, produces a different hash and therefore invalidates every approval of the previous
content. ``scope_digest`` summarises what the plan may touch and is stored in the approval
so that the policy can check scope without re-deriving it from free-form fields.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import StrictInt, model_validator

from hermes_homemanager.domain.canonical import sha256_hex
from hermes_homemanager.domain.effects import WRITE_EFFECT_CLASSES, EffectClass, Level
from hermes_homemanager.domain.system import ActionList, KeyEvent, SystemIdentity
from hermes_homemanager.domain.types import DisplayName, FrozenModel, Identifier, SchemaVersion, Sha256Hex

__all__ = [
    "MAX_OPERATIONS_PER_PLAN",
    "MAX_REQUESTED_VALIDITY_S",
    "Exclusion",
    "Operation",
    "OperationKind",
    "PlanInvalid",
    "ProgrammingPlan",
]

MAX_OPERATIONS_PER_PLAN = 500
MAX_REQUESTED_VALIDITY_S = 3600
PLAN_SCHEMA_VERSION = 1
_LEVEL_EFFECT = {Level.L2: EffectClass.CONFIG_WRITE, Level.L3: EffectClass.REGISTRY_WRITE}


class PlanInvalid(ValueError):
    """Structural problem in a plan. A plan that fails validation can never be approved."""


class OperationKind(StrEnum):
    CREATE = "CREATE"  # empty -> non-empty
    REPLACE = "REPLACE"  # non-empty -> different non-empty
    REMOVE = "REMOVE"  # non-empty -> empty


class Operation(FrozenModel):
    op_id: Identifier
    operation: Identifier
    """Catalog operation id (e.g. ``keyevent.actions.replace``). Checked against the catalog by the policy."""
    effect_class: EffectClass
    kind: OperationKind
    key_event: KeyEvent
    expected_before: ActionList
    intended: ActionList
    lot: Identifier
    justification: DisplayName | None = None

    @model_validator(mode="after")
    def _consistent_kind(self) -> Operation:
        before_empty, after_empty = self.expected_before.is_empty, self.intended.is_empty
        if self.expected_before == self.intended:
            raise ValueError(f"operation {self.op_id} is a no-op; exclude it instead")
        expected = (
            OperationKind.CREATE if before_empty else OperationKind.REMOVE if after_empty else OperationKind.REPLACE
        )
        if self.kind is not expected:
            raise ValueError(f"operation {self.op_id}: kind {self.kind} does not match the transition ({expected})")
        return self

    def scope_entry(self) -> dict[str, str]:
        return {
            "op_id": self.op_id,
            "operation": self.operation,
            "effect_class": self.effect_class.value,
            "key": self.key_event.key,
        }


class Exclusion(FrozenModel):
    """A key event deliberately left untouched (field pending, temporary, decision missing)."""

    key_event: KeyEvent
    reason: DisplayName


class ProgrammingPlan(FrozenModel):
    schema_version: SchemaVersion = PLAN_SCHEMA_VERSION
    plan_id: Identifier
    target: SystemIdentity
    level: Level
    reference_snapshot_digest: Sha256Hex
    operations: tuple[Operation, ...]
    exclusions: tuple[Exclusion, ...] = ()
    lots: tuple[Identifier, ...]
    pilot_op_id: Identifier
    requested_validity_s: StrictInt = 1800
    created_by: Identifier

    @model_validator(mode="after")
    def _structure(self) -> ProgrammingPlan:
        if not self.operations:
            raise ValueError("a plan needs at least one operation")
        if len(self.operations) > MAX_OPERATIONS_PER_PLAN:
            raise ValueError(f"at most {MAX_OPERATIONS_PER_PLAN} operations per plan")
        if not 60 <= self.requested_validity_s <= MAX_REQUESTED_VALIDITY_S:
            raise ValueError(f"requested validity must be between 60 and {MAX_REQUESTED_VALIDITY_S} seconds")
        if self.level not in _LEVEL_EFFECT:
            raise ValueError("plans exist only for L2 (programming) or L3 (administration)")
        op_ids = [o.op_id for o in self.operations]
        if len(set(op_ids)) != len(op_ids):
            raise ValueError("duplicate op_id")
        keys = [o.key_event.key for o in self.operations]
        if len(set(keys)) != len(keys):
            raise ValueError("one operation per key event")
        if self.pilot_op_id not in op_ids:
            raise ValueError("pilot_op_id must reference an operation of the plan")
        if len(set(self.lots)) != len(self.lots):
            raise ValueError("duplicate lot id")
        lots = set(self.lots)
        for o in self.operations:
            if o.lot not in lots:
                raise ValueError(f"operation {o.op_id} references unknown lot {o.lot}")
            if o.effect_class not in WRITE_EFFECT_CLASSES:
                raise ValueError(f"operation {o.op_id} has non-write effect class {o.effect_class}")
            if o.effect_class is not _LEVEL_EFFECT[self.level]:
                raise ValueError(f"an {self.level} plan may only contain {_LEVEL_EFFECT[self.level]} operations")
        excluded = {e.key_event.key for e in self.exclusions}
        if excluded & set(keys):
            raise ValueError("a key event cannot be both an operation and an exclusion")
        return self

    @property
    def plan_hash(self) -> str:
        return sha256_hex(self.model_dump(mode="json"))

    @property
    def scope_digest(self) -> str:
        return sha256_hex(
            {
                "target": self.target.digest,
                "level": self.level.value,
                "reference_snapshot_digest": self.reference_snapshot_digest,
                "operations": sorted((o.scope_entry() for o in self.operations), key=lambda e: e["op_id"]),
            }
        )

    def operation(self, op_id: str) -> Operation:
        for o in self.operations:
            if o.op_id == op_id:
                return o
        raise KeyError(op_id)
