"""Execution contracts: ledger, lease/fencing and revert derivation (ADR-0010, SECURITY §13.8).

SP01 delivers the models, the allowed state transitions and pure helpers. The executor
(SP04, BL-405) and the persistent Lock Manager (SP02, BL-208) implement them.

Known limitation (Gate A): a fencing token orders writers that go **through the broker**.
It does not and cannot stop changes made directly on the platform by third parties (the
end-user app, another person in a browser, another integrator). Those are only detected
by the per-operation precondition and the final full-scope diff.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Protocol

from pydantic import StrictInt, model_validator

from hermes_homemanager.domain.canonical import sha256_hex
from hermes_homemanager.domain.plan import Operation, OperationKind, ProgrammingPlan
from hermes_homemanager.domain.types import EpochSeconds, FrozenModel, Identifier, Sha256Hex

__all__ = [
    "TERMINAL_STATUSES",
    "ExecutionLedger",
    "IllegalTransition",
    "Lease",
    "LedgerEntry",
    "LockManager",
    "OperationStatus",
    "revert_operations",
]


class OperationStatus(StrEnum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"  # written to the ledger (fsync) before the platform write
    OK = "OK"
    JA_CONFORME = "JA_CONFORME"  # already in the intended state: nothing written
    ISOLADA_ESTADO_DIVERGENTE = "ISOLADA_ESTADO_DIVERGENTE"  # neither before nor intended: never overwritten
    FALHA_PERSISTENCIA = "FALHA_PERSISTENCIA"  # written but read-back differs
    ERRO = "ERRO"


TERMINAL_STATUSES = frozenset(
    {
        OperationStatus.OK,
        OperationStatus.JA_CONFORME,
        OperationStatus.ISOLADA_ESTADO_DIVERGENTE,
        OperationStatus.FALHA_PERSISTENCIA,
        OperationStatus.ERRO,
    }
)

_ALLOWED: dict[OperationStatus, frozenset[OperationStatus]] = {
    OperationStatus.PENDING: frozenset(
        {
            OperationStatus.IN_PROGRESS,
            OperationStatus.JA_CONFORME,
            OperationStatus.ISOLADA_ESTADO_DIVERGENTE,
            OperationStatus.ERRO,
        }
    ),
    # After a crash an IN_PROGRESS operation is re-read: it may turn out OK, still at the
    # previous state (write again, stays IN_PROGRESS), or diverged.
    OperationStatus.IN_PROGRESS: frozenset(
        {
            OperationStatus.IN_PROGRESS,
            OperationStatus.OK,
            OperationStatus.FALHA_PERSISTENCIA,
            OperationStatus.ISOLADA_ESTADO_DIVERGENTE,
            OperationStatus.ERRO,
        }
    ),
}


class IllegalTransition(ValueError):
    pass


_RESERVED_LEDGER_FIELDS = frozenset({"op_id", "status", "attempts"})


class LedgerEntry(FrozenModel):
    op_id: Identifier
    status: OperationStatus = OperationStatus.PENDING
    attempts: StrictInt = 0
    fencing_token: StrictInt | None = None
    read_before_digest: Sha256Hex | None = None
    read_after_digest: Sha256Hex | None = None
    complement_before_digest: Sha256Hex | None = None
    complement_after_digest: Sha256Hex | None = None


class ExecutionLedger(FrozenModel):
    execution_id: Identifier
    plan_hash: Sha256Hex
    approval_id: Identifier
    entries: tuple[LedgerEntry, ...]

    @model_validator(mode="after")
    def _unique(self) -> ExecutionLedger:
        ids = [e.op_id for e in self.entries]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate op_id in ledger")
        return self

    @classmethod
    def start(cls, execution_id: str, plan: ProgrammingPlan, approval_id: str) -> ExecutionLedger:
        return cls(
            execution_id=execution_id,
            plan_hash=plan.plan_hash,
            approval_id=approval_id,
            entries=tuple(LedgerEntry(op_id=o.op_id) for o in plan.operations),
        )

    def entry(self, op_id: str) -> LedgerEntry:
        for e in self.entries:
            if e.op_id == op_id:
                return e
        raise KeyError(op_id)

    def transition(self, op_id: str, new: OperationStatus, **fields: object) -> ExecutionLedger:
        """Move one entry to ``new``. ``fields`` may only carry evidence (token, digests): the state machine
        fields ``op_id``, ``status`` and ``attempts`` are owned by this method and can never be supplied."""
        reserved = _RESERVED_LEDGER_FIELDS & fields.keys()
        if reserved:
            raise IllegalTransition(f"{op_id}: fields {sorted(reserved)} are managed by the state machine")
        current = self.entry(op_id)
        if new not in _ALLOWED.get(current.status, frozenset()):
            raise IllegalTransition(f"{op_id}: {current.status} -> {new} is not allowed")
        attempts = current.attempts + (1 if new is OperationStatus.IN_PROGRESS else 0)
        # Full validation of the merged entry (model_copy(update=...) would skip it).
        updated = LedgerEntry.model_validate({**current.model_dump(), **fields, "status": new, "attempts": attempts})
        return self.model_copy(update={"entries": tuple(updated if e.op_id == op_id else e for e in self.entries)})

    def pending_for_resume(self) -> tuple[str, ...]:
        """Operations a resume must (re)consider, in plan order. Terminal ones are never redone."""
        return tuple(e.op_id for e in self.entries if e.status not in TERMINAL_STATUSES)

    def done(self) -> bool:
        return all(e.status in TERMINAL_STATUSES for e in self.entries)


class Lease(FrozenModel):
    system_digest: Sha256Hex
    owner: Identifier  # execution_id
    fencing_token: StrictInt
    expires_at: EpochSeconds


class LockManager(Protocol):
    """Contract for the broker Lock Manager (implemented in SP02, BL-208).

    * ``acquire``, ``check`` and ``release`` must each be atomic relative to each other;
      different owners cannot acquire live leases for the same system concurrently.
      Reacquisition by the current owner replaces its lease with a new token;
    * ``acquire`` returns a lease with a fencing token strictly greater than every token
      previously issued for the same system, or ``None`` while another owner's live lease exists;
    * ``check`` must be called before every platform write. It requires an exact match of
      system, owner, token and expiry with the active lease, and an unexpired deadline.
      Older tokens raise ``STALE_FENCING_TOKEN``; missing, released, mismatched or expired
      leases raise ``LOCKED``. A check is not a reservation: release or replacement may
      happen afterwards, so the write boundary must also enforce fencing;
    * ``release`` only succeeds for an exact match with the currently registered lease,
      including its expiry. It may remove an expired lease that has not been replaced.

    The in-memory reference serializes threads sharing one instance, not processes; the
    persistent broker implementation remains SP02. Fencing cannot prevent direct changes
    by third parties on the platform; preconditions and the final diff detect those changes.
    """

    def acquire(self, system_digest: str, owner: str, ttl_s: int, now: int) -> Lease | None: ...

    def check(self, lease: Lease, now: int) -> None: ...

    def release(self, lease: Lease) -> None: ...


def revert_operations(plan: ProgrammingPlan, ledger: ExecutionLedger) -> tuple[Operation, ...]:
    """Operations that undo what an execution actually changed (PROGRAMMING-ENGINE §7).

    Only ``OK`` operations are reverted; their precondition becomes the state that was
    written. The result feeds a **new** plan that needs its own approval.
    """
    if ledger.plan_hash != plan.plan_hash:
        raise ValueError("ledger does not belong to this plan")
    out = []
    for o in plan.operations:
        if ledger.entry(o.op_id).status is not OperationStatus.OK:
            continue
        kind = (
            OperationKind.CREATE
            if o.intended.is_empty
            else OperationKind.REMOVE
            if o.expected_before.is_empty
            else OperationKind.REPLACE
        )
        rev_id = f"rev-{o.op_id}"
        if len(rev_id) > 128:  # keep ids unique: plain truncation could make two reverts collide
            rev_id = f"rev-{sha256_hex(o.op_id)[:32]}"
        out.append(
            o.model_copy(
                update={
                    "op_id": rev_id,
                    "kind": kind,
                    "expected_before": o.intended,
                    "intended": o.expected_before,
                    "justification": None,
                }
            )
        )
    return tuple(Operation.model_validate(x.model_dump()) for x in out)
