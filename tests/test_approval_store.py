"""Trusted-library tests only: synthetic plans and public RFC vectors, no agent or connector."""

from __future__ import annotations

import secrets
import sqlite3
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from multiprocessing import get_context
from multiprocessing.synchronize import Barrier
from pathlib import Path
from typing import cast

import pytest

from hermes_homemanager.domain.approval import ApprovalRecord, ApprovalStatus, OperatorIdentity
from hermes_homemanager.domain.approval_store import ApprovalDenied, ApprovalStore, create_store
from hermes_homemanager.domain.effects import EffectClass, Level
from hermes_homemanager.domain.plan import Operation, OperationKind, ProgrammingPlan
from hermes_homemanager.domain.system import Action, ActionList, KeyEvent, KeyEventKind, SystemIdentity


@pytest.fixture
def plan() -> ProgrammingPlan:
    return ProgrammingPlan(
        plan_id="plan-a",
        target=SystemIdentity(
            system_code="system-a", login="synthetic", origin="https://a.example.invalid", interface_version="v1"
        ),
        level=Level.L2,
        reference_snapshot_digest="a" * 64,
        operations=(
            Operation(
                op_id="op-a",
                operation="keyevent.actions.replace",
                effect_class=EffectClass.CONFIG_WRITE,
                kind=OperationKind.CREATE,
                key_event=KeyEvent(module_id="m", input_index=1, event=KeyEventKind.CLICK),
                expected_before=ActionList(),
                intended=ActionList(actions=(Action(device_id="d", environment_id="e", action_code="ON"),)),
                lot="lot-a",
            ),
        ),
        lots=("lot-a",),
        pilot_op_id="op-a",
        requested_validity_s=60,
        created_by="operator-a",
    )


IDENTITY = OperatorIdentity(kind="os_user", issuer="authority-a", subject_digest="c" * 64)
# Public RFC 6238 Appendix B SHA-256 vector, t=59. No enrolled credential.
VECTOR_KEY = bytes(48 + ((i + 1) % 10) for i in range(32))


@pytest.fixture
def db(tmp_path: Path) -> Path:
    path = tmp_path / "approvals.sqlite"
    create_store(path)
    return path


def backend(
    db: Path,
    *,
    at: int = 59,
    operator: str = "operator-a",
    identity: OperatorIdentity = IDENTITY,
    key: bytes = VECTOR_KEY,
) -> ApprovalStore:
    return ApprovalStore(db, operator_id=operator, identity=identity, totp_key=key, clock=lambda: at)


def consume(store: ApprovalStore, plan: ProgrammingPlan, record: ApprovalRecord) -> ApprovalRecord:
    return store.consume(plan, approval_id=record.approval_id, nonce=record.nonce, execution_id="run-a")


def test_committed_consumption_survives_reopen(db: Path, plan: ProgrammingPlan) -> None:
    issued = backend(db).issue(plan, response="46119246")
    assert isinstance(issued, ApprovalRecord)
    assert (issued.factor_counter, issued.issued_at, issued.expires_at) == (1, 59, 119)
    assert issued.status is ApprovalStatus.PENDING
    assert (issued.identity, issued.operator_id) == (IDENTITY, "operator-a")
    assert (
        issued.plan_hash,
        issued.scope_digest,
        issued.system_digest,
        issued.reference_snapshot_digest,
        issued.level,
    ) == (plan.plan_hash, plan.scope_digest, plan.target.digest, plan.reference_snapshot_digest, Level.L2)
    consumed = consume(backend(db), plan, issued)
    assert consumed == issued.model_copy(update={"status": ApprovalStatus.CONSUMED, "consumed_by": "run-a"})
    with closing(sqlite3.connect(db)) as reopened:
        assert reopened.execute("SELECT status, consumed_by FROM approvals").fetchall() == [("consumed", "run-a")]
    with pytest.raises(ApprovalDenied):
        consume(backend(db), plan, issued)
    with pytest.raises(ApprovalDenied):
        backend(db).issue(plan, response="46119246")


def test_invalid_factor_or_client_record_cannot_issue(db: Path, plan: ProgrammingPlan) -> None:
    store = backend(db)
    for bad in ("00000000", chr(0xFF11) * 8, "46119246\n", "68084774"):
        with pytest.raises(ApprovalDenied, match=r"^factor denied$"):
            store.issue(plan, response=bad)
    issued = store.issue(plan, response="46119246")
    later = backend(db, at=1_111_111_109)
    fake = issued.model_copy(update={"factor_counter": 99, "nonce": "0" * 64})
    with pytest.raises(ApprovalDenied, match=r"^factor denied$"):
        later.issue(plan, response=cast(str, fake))
    assert later.issue(plan, response="68084774").factor_counter > issued.factor_counter


def test_newer_step_supersedes_pending_and_floor_is_not_per_plan(db: Path, plan: ProgrammingPlan) -> None:
    first = backend(db, at=1_111_111_109)
    later = backend(db, at=1_111_111_111)
    old = first.issue(plan, response="68084774")
    new = later.issue(plan, response="67062674")
    assert new.issued_at < old.expires_at and new.nonce != old.nonce
    with pytest.raises(ApprovalDenied):
        consume(later, plan, old)
    other = plan.model_copy(update={"plan_id": "other"})
    with pytest.raises(ApprovalDenied):
        first.issue(other, response="68084774")
    # Also reject a previously *unused* counter below the floor, despite a valid code for it.
    with pytest.raises(ApprovalDenied):
        backend(db).issue(other, response="46119246")
    assert consume(later, plan, new).consumed_by == "run-a"


def test_execution_must_match_handles_principal_and_plan(db: Path, plan: ProgrammingPlan) -> None:
    store = backend(db)
    issued = store.issue(plan, response="46119246")
    for field, value in (("approval_id", "missing"), ("nonce", "0" * 64)):
        with pytest.raises(ApprovalDenied):
            consume(store, plan, issued.model_copy(update={field: value}))
    for other in (
        backend(db, operator="operator-b"),
        backend(db, identity=IDENTITY.model_copy(update={"issuer": "authority-b"}), key=bytes(range(32))),
        backend(db, identity=IDENTITY.model_copy(update={"subject_digest": "d" * 64}), key=bytes(range(32))),
    ):
        with pytest.raises(ApprovalDenied):
            consume(other, plan, issued)
    for other_plan in (
        plan.model_copy(update={"plan_id": "plan-b"}),
        plan.model_copy(update={"reference_snapshot_digest": "b" * 64}),
        plan.model_copy(update={"target": plan.target.model_copy(update={"origin": "https://b.invalid"})}),
        plan.model_copy(
            update={"operations": (plan.operations[0].model_copy(update={"op_id": "other"}),), "pilot_op_id": "other"}
        ),
    ):
        with pytest.raises(ApprovalDenied):
            consume(store, other_plan, issued)
    assert consume(store, plan, issued).approval_id == issued.approval_id


@pytest.mark.parametrize("now", [58, 119, 120])
def test_outside_validity_window(db: Path, plan: ProgrammingPlan, now: int) -> None:
    issued = backend(db).issue(plan, response="46119246")
    with pytest.raises(ApprovalDenied):
        consume(backend(db, at=now), plan, issued)


def test_factor_and_scope_cannot_be_selected_by_request(db: Path, plan: ProgrammingPlan) -> None:
    other = IDENTITY.model_copy(update={"issuer": "authority-b"})
    with pytest.raises(ApprovalDenied, match="factor denied"):
        backend(db, identity=other, key=bytes(range(32))).issue(plan, response="46119246")
    with pytest.raises(ValueError, match="local operator"):
        backend(db, identity=IDENTITY.model_copy(update={"kind": "platform"}))
    l3 = ProgrammingPlan.model_validate(
        {
            **plan.model_dump(),
            "level": Level.L3,
            "operations": [{**plan.operations[0].model_dump(), "effect_class": EffectClass.REGISTRY_WRITE}],
        }
    )
    with pytest.raises(ApprovalDenied, match="only L2"):
        backend(db).issue(l3, response="46119246")
    approved = backend(db).issue(plan, response="46119246")
    assert consume(backend(db, at=approved.expires_at - 1), plan, approved).consumed_by == "run-a"


def test_failed_insert_does_not_revoke_or_advance_floor(
    db: Path, plan: ProgrammingPlan, monkeypatch: pytest.MonkeyPatch
) -> None:
    old = backend(db, at=1_111_111_109).issue(plan, response="68084774")
    later = backend(db, at=1_111_111_111)
    # Force a nonce collision after the revocation UPDATE; the whole issuance must roll back.
    with monkeypatch.context() as patch:
        patch.setattr(secrets, "token_hex", lambda n: old.nonce if n == 32 else "other-id")
        with pytest.raises(sqlite3.IntegrityError):
            later.issue(plan, response="67062674")
    assert consume(later, plan, old).consumed_by == "run-a"
    assert later.issue(plan, response="67062674").factor_counter > old.factor_counter


def test_invalid_execution_id_does_not_consume(db: Path, plan: ProgrammingPlan) -> None:
    store = backend(db)
    issued = store.issue(plan, response="46119246")
    with pytest.raises(ValueError, match="valid string"):
        store.consume(plan, approval_id=issued.approval_id, nonce=issued.nonce, execution_id=cast(str, 42))
    assert consume(store, plan, issued).consumed_by == "run-a"


# A rendezvous inside each job ensures two distinct processes (and SQLite connections) race.
_rendezvous: Barrier


def _worker_init(rendezvous: Barrier) -> None:
    global _rendezvous  # noqa: PLW0603 -- set once in each freshly spawned worker
    _rendezvous = rendezvous


def _contend(db: Path, plan: ProgrammingPlan, record: ApprovalRecord | None, run: str) -> ApprovalRecord | None:
    store = backend(db)
    _rendezvous.wait(timeout=20)
    try:
        if record is None:
            return store.issue(plan, response="46119246")
        return store.consume(plan, approval_id=record.approval_id, nonce=record.nonce, execution_id=run)
    except ApprovalDenied:
        return None


def test_two_processes_one_issuance_then_one_execution(db: Path, plan: ProgrammingPlan) -> None:
    ctx = get_context("spawn")
    with ProcessPoolExecutor(2, mp_context=ctx, initializer=_worker_init, initargs=(ctx.Barrier(2),)) as pool:
        issued = [r for r in pool.map(_contend, (db, db), (plan, plan), (None, None), ("x", "y")) if r is not None]
        assert len(issued) == 1
        results = list(pool.map(_contend, (db, db), (plan, plan), issued * 2, ("run-x", "run-y")))
        assert [r.consumed_by for r in results if r] in (["run-x"], ["run-y"])
        for run, result in zip(("run-x", "run-y"), results, strict=True):
            if result is not None:
                assert result.status is ApprovalStatus.CONSUMED and result.consumed_by == run
    with pytest.raises(ApprovalDenied):
        consume(backend(db), plan, issued[0])
