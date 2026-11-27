"""Domain model: plans, hashes, snapshots, execution contracts (BL-103, ADR-0005, ADR-0010)."""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from hermes_homemanager.domain import (
    Action,
    ActionList,
    EffectClass,
    Exclusion,
    KeyEvent,
    KeyEventKind,
    Level,
    Operation,
    OperationKind,
    ProgrammingPlan,
    SystemIdentity,
    SystemSnapshot,
    diff_snapshots,
)
from hermes_homemanager.domain.approval import (
    ApprovalChannel,
    ApprovalFactor,
    ApprovalRecord,
    ApprovalStatus,
    OperatorIdentity,
)
from hermes_homemanager.domain.execution import (
    ExecutionLedger,
    IllegalTransition,
    OperationStatus,
    revert_operations,
)
from hermes_homemanager.fixtures import generate_system, synthetic_identity
from tests.conftest import NOW, make_plan

H = "a" * 64


@pytest.fixture
def plan(system_a: tuple) -> ProgrammingPlan:  # type: ignore[type-arg]
    inv, state = system_a
    snap = SystemSnapshot.build(inv.system, NOW, {k: state.get(k, ActionList()) for k in inv.key_events()})
    return make_plan(inv, state, snap.digest)


# ---- identity -------------------------------------------------------------------------
def test_identity_rejects_plain_http_origin() -> None:
    with pytest.raises(ValidationError):
        SystemIdentity(system_code="SYS-DEMO-X", login="x", origin="http://hm.example.invalid", interface_version="v")


def test_identity_digest_changes_with_any_field() -> None:
    a = synthetic_identity("A")
    for field, value in [
        ("login", "other"),
        ("origin", "https://other.example.invalid"),
        ("interface_version", "SIM-2"),
    ]:
        assert a.model_copy(update={field: value}).digest != a.digest


# ---- plan hash (CAN-02 at plan level, APR-03 precondition) ------------------------------
@pytest.mark.security
def test_plan_hash_is_stable_across_serialization_roundtrip(plan: ProgrammingPlan) -> None:
    again = ProgrammingPlan.model_validate(json.loads(plan.model_dump_json()))
    assert again.plan_hash == plan.plan_hash
    assert again.scope_digest == plan.scope_digest


@pytest.mark.security
@pytest.mark.parametrize(
    "mutate",
    [
        lambda p: p.model_copy(update={"plan_id": "plan-002"}),
        lambda p: p.model_copy(update={"requested_validity_s": 1801}),
        lambda p: p.model_copy(update={"created_by": "op-bob"}),
        lambda p: p.model_copy(update={"reference_snapshot_digest": "b" * 64}),
        lambda p: p.model_copy(update={"target": p.target.model_copy(update={"login": "demo-z"})}),
        lambda p: p.model_copy(update={"operations": p.operations[:-1]}),
        lambda p: p.model_copy(update={"operations": tuple(reversed(p.operations))}),
        lambda p: p.model_copy(
            update={"operations": (p.operations[0].model_copy(update={"justification": "x"}), *p.operations[1:])}
        ),
        lambda p: p.model_copy(
            update={
                "exclusions": (
                    Exclusion(
                        key_event=KeyEvent(module_id="mod-a03", input_index=12, event=KeyEventKind.HOLD), reason="r"
                    ),
                )
            }
        ),
    ],
)
def test_can02_any_plan_change_changes_the_hash(plan: ProgrammingPlan, mutate) -> None:  # type: ignore[no-untyped-def]
    assert mutate(plan).plan_hash != plan.plan_hash


@pytest.mark.security
def test_scope_digest_ignores_cosmetic_fields_but_not_scope(plan: ProgrammingPlan) -> None:
    cosmetic = plan.model_copy(update={"plan_id": "plan-xyz", "created_by": "op-bob"})
    assert cosmetic.scope_digest == plan.scope_digest
    assert cosmetic.plan_hash != plan.plan_hash
    narrower = plan.model_copy(update={"operations": plan.operations[:1]})
    assert narrower.scope_digest != plan.scope_digest


def _op(**over: object) -> Operation:
    base: dict[str, object] = {
        "op_id": "op-1",
        "operation": "keyevent.actions.replace",
        "effect_class": EffectClass.CONFIG_WRITE,
        "kind": OperationKind.CREATE,
        "key_event": KeyEvent(module_id="mod-a01", input_index=1, event=KeyEventKind.HOLD),
        "expected_before": ActionList(),
        "intended": ActionList(actions=(Action(device_id="dev-a0101", action_code="ON", environment_id="env-00"),)),
        "lot": "lot-1",
    }
    base.update(over)
    return Operation(**base)  # type: ignore[arg-type]


def test_operation_kind_must_match_transition() -> None:
    assert _op().kind is OperationKind.CREATE
    with pytest.raises(ValidationError, match="does not match"):
        _op(kind=OperationKind.REPLACE)
    with pytest.raises(ValidationError, match="no-op"):
        _op(intended=ActionList())


def _plan(ops: tuple[Operation, ...], **over: object) -> ProgrammingPlan:
    base: dict[str, object] = {
        "plan_id": "p",
        "target": synthetic_identity("A"),
        "level": Level.L2,
        "reference_snapshot_digest": H,
        "operations": ops,
        "lots": ("lot-1",),
        "pilot_op_id": ops[0].op_id if ops else "op-1",
        "created_by": "op-alice",
    }
    base.update(over)
    return ProgrammingPlan(**base)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        ({"operations": ()}, "at least one"),
        ({"level": Level.L1}, "only for L2"),
        ({"level": Level.L4}, "only for L2"),
        ({"pilot_op_id": "op-x"}, "pilot_op_id"),
        ({"lots": ("lot-2",)}, "unknown lot"),
        ({"lots": ("lot-1", "lot-1")}, "duplicate lot"),
        ({"requested_validity_s": 30}, "validity"),
        ({"requested_validity_s": 7200}, "validity"),
        ({"schema_version": 2}, "schema_version"),
        ({"level": Level.L3}, "only contain REGISTRY_WRITE"),
    ],
)
def test_plan_structure_is_validated(kwargs: dict, match: str) -> None:  # type: ignore[type-arg]
    with pytest.raises(ValidationError, match=match):
        _plan((_op(),), **kwargs)


def test_plan_rejects_duplicates_and_conflicting_exclusions() -> None:
    with pytest.raises(ValidationError, match="duplicate op_id"):
        _plan((_op(), _op()))
    with pytest.raises(ValidationError, match="one operation per key event"):
        _plan((_op(), _op(op_id="op-2")))
    with pytest.raises(ValidationError, match="both an operation and an exclusion"):
        _plan((_op(),), exclusions=(Exclusion(key_event=_op().key_event, reason="x"),))


@pytest.mark.security
def test_plan_rejects_non_write_and_forbidden_effect_classes() -> None:
    for effect in (EffectClass.READ, EffectClass.ACTUATE, EffectClass.UNKNOWN, EffectClass.SYSTEM_CRITICAL):
        with pytest.raises(ValidationError, match="non-write effect class"):
            _plan((_op(effect_class=effect),))


def test_plan_rejects_too_many_operations() -> None:
    ops = tuple(
        _op(
            op_id=f"op-{i}",
            key_event=KeyEvent(module_id=f"mod-{i // 64:03d}", input_index=i % 64 + 1, event=KeyEventKind.HOLD),
        )
        for i in range(501)
    )
    with pytest.raises(ValidationError, match="at most 500"):
        _plan(ops)


def test_plan_operation_lookup(plan: ProgrammingPlan) -> None:
    assert plan.operation("op-001").op_id == "op-001"
    with pytest.raises(KeyError):
        plan.operation("nope")


# ---- snapshots ----------------------------------------------------------------------
def test_snapshot_digest_ignores_time_and_detects_changes() -> None:
    inv, state = generate_system(7)
    full = {k: state.get(k, ActionList()) for k in inv.key_events()}
    s1 = SystemSnapshot.build(inv.system, NOW, full)
    s2 = SystemSnapshot.build(inv.system, NOW + 99, full)
    assert s1.digest == s2.digest
    k = inv.key_events()[0]
    dev = next(d for d in inv.devices if "ON" in d.allowed_actions)
    new_list = ActionList(
        actions=(Action(device_id=dev.device_id, action_code="ON", environment_id=dev.environment_id),)
    )
    assert new_list != full[k]
    s3 = SystemSnapshot.build(inv.system, NOW, {**full, k: new_list})
    assert s3.digest != s1.digest
    diff = diff_snapshots(s1, s3)
    assert [c.key for c in diff] == [k.key]
    assert diff[0].before == full[k]
    assert diff[0].after == new_list
    assert s1.get(k) == full[k]
    assert diff_snapshots(s1, s2) == ()


def test_snapshot_rejects_unsorted_duplicate_and_cross_system_diff() -> None:
    inv, state = generate_system(7)
    full = {k: state.get(k, ActionList()) for k in inv.key_events()}
    s1 = SystemSnapshot.build(inv.system, NOW, full)
    with pytest.raises(ValidationError, match="sorted"):
        SystemSnapshot(system=inv.system, taken_at=NOW, states=tuple(reversed(s1.states)))
    with pytest.raises(ValidationError, match="duplicate"):
        SystemSnapshot(system=inv.system, taken_at=NOW, states=(s1.states[0], s1.states[0]))
    other = SystemSnapshot(system=synthetic_identity("B"), taken_at=NOW, states=())
    with pytest.raises(ValueError, match="different systems"):
        diff_snapshots(s1, other)


def test_diff_reports_appearing_and_vanishing_positions() -> None:
    inv, _ = generate_system(7)
    ks = inv.key_events()
    a = SystemSnapshot.build(inv.system, NOW, {ks[0]: ActionList()})
    b = SystemSnapshot.build(inv.system, NOW, {ks[1]: ActionList()})
    assert {c.key for c in diff_snapshots(a, b)} == {ks[0].key, ks[1].key}


# ---- approval record ------------------------------------------------------------------
def _approval(**over: object) -> ApprovalRecord:
    base: dict[str, object] = {
        "approval_id": "apr-1",
        "operator_id": "op-alice",
        "identity": OperatorIdentity(kind="os_user", issuer="unix", subject_digest=H),
        "channel": ApprovalChannel.LOCAL_CLI,
        "factor": ApprovalFactor.TOTP,
        "system_digest": H,
        "plan_hash": H,
        "scope_digest": H,
        "reference_snapshot_digest": H,
        "level": Level.L2,
        "issued_at": NOW,
        "expires_at": NOW + 1800,
        "nonce": H,
        "factor_counter": 1,
    }
    base.update(over)
    return ApprovalRecord(**base)  # type: ignore[arg-type]


@pytest.mark.security
@pytest.mark.parametrize(
    ("over", "match"),
    [
        ({"expires_at": NOW}, "expire after"),
        ({"expires_at": NOW + 3601}, "cannot exceed"),
        ({"level": Level.L1}, "only for L2 or L3"),
        ({"level": Level.L4}, "only for L2 or L3"),
        ({"status": ApprovalStatus.CONSUMED}, "consumed_by"),
        ({"consumed_by": "exec-1"}, "consumed_by"),
        ({"factor_counter": -1}, "non-negative"),
        ({"code": "123456"}, "Extra inputs"),
    ],
)
def test_approval_record_rules(over: dict, match: str) -> None:  # type: ignore[type-arg]
    with pytest.raises(ValidationError, match=match):
        _approval(**over)


@pytest.mark.security
def test_approval_record_has_no_field_for_the_factor_code() -> None:
    # The code itself must never be stored or logged (Gate A): the record only keeps a counter.
    fields = set(ApprovalRecord.model_fields)
    assert not fields & {"code", "totp", "otp", "secret", "password", "token"}


# ---- execution ledger and revert -------------------------------------------------------
def test_ledger_transitions_and_resume(plan: ProgrammingPlan) -> None:
    led = ExecutionLedger.start("exec-1", plan, "apr-1")
    assert led.pending_for_resume() == ("op-001", "op-002", "op-003")
    led = led.transition("op-001", OperationStatus.IN_PROGRESS, fencing_token=5)
    led = led.transition("op-001", OperationStatus.IN_PROGRESS)  # crash, re-read, still before: write again
    assert led.entry("op-001").attempts == 2
    led = led.transition("op-001", OperationStatus.OK)
    led = led.transition("op-002", OperationStatus.JA_CONFORME)
    assert led.pending_for_resume() == ("op-003",)
    assert not led.done()
    led = led.transition("op-003", OperationStatus.ISOLADA_ESTADO_DIVERGENTE)
    assert led.done()


@pytest.mark.security
@pytest.mark.parametrize(
    ("first", "then"),
    [
        (OperationStatus.OK, OperationStatus.IN_PROGRESS),  # never redo a confirmed write
        (OperationStatus.JA_CONFORME, OperationStatus.IN_PROGRESS),
        (OperationStatus.ISOLADA_ESTADO_DIVERGENTE, OperationStatus.IN_PROGRESS),  # never overwrite divergence
        (None, OperationStatus.OK),  # OK only after IN_PROGRESS + read-back
        (None, OperationStatus.FALHA_PERSISTENCIA),
    ],
)
def test_ledger_forbidden_transitions(
    plan: ProgrammingPlan, first: OperationStatus | None, then: OperationStatus
) -> None:
    led = ExecutionLedger.start("exec-1", plan, "apr-1")
    if first is OperationStatus.OK:
        led = led.transition("op-001", OperationStatus.IN_PROGRESS).transition("op-001", OperationStatus.OK)
    elif first is not None:
        led = led.transition("op-001", first)
    with pytest.raises(IllegalTransition):
        led.transition("op-001", then)


def test_ledger_rejects_duplicates_and_unknown_ops(plan: ProgrammingPlan) -> None:
    led = ExecutionLedger.start("exec-1", plan, "apr-1")
    with pytest.raises(KeyError):
        led.entry("nope")
    with pytest.raises(ValidationError, match="duplicate"):
        ExecutionLedger(execution_id="e", plan_hash=H, approval_id="a", entries=(led.entries[0], led.entries[0]))


def test_revert_inverts_only_confirmed_writes(plan: ProgrammingPlan) -> None:
    led = ExecutionLedger.start("exec-1", plan, "apr-1")
    led = led.transition("op-001", OperationStatus.IN_PROGRESS).transition("op-001", OperationStatus.OK)
    led = led.transition("op-002", OperationStatus.JA_CONFORME)
    rev = revert_operations(plan, led)
    assert [o.op_id for o in rev] == ["rev-op-001"]
    orig = plan.operation("op-001")
    assert rev[0].expected_before == orig.intended
    assert rev[0].intended == orig.expected_before
    other = plan.model_copy(update={"plan_id": "other"})
    with pytest.raises(ValueError, match="does not belong"):
        revert_operations(other, led)


def test_revert_kinds_for_create_and_remove() -> None:
    create = _op()
    remove = _op(
        op_id="op-2",
        kind=OperationKind.REMOVE,
        key_event=KeyEvent(module_id="mod-a01", input_index=2, event=KeyEventKind.HOLD),
        expected_before=create.intended,
        intended=ActionList(),
    )
    p = _plan((create, remove))
    led = ExecutionLedger.start("e", p, "a")
    for op_id in ("op-1", "op-2"):
        led = led.transition(op_id, OperationStatus.IN_PROGRESS).transition(op_id, OperationStatus.OK)
    kinds = {o.op_id: o.kind for o in revert_operations(p, led)}
    assert kinds == {"rev-op-1": OperationKind.REMOVE, "rev-op-2": OperationKind.CREATE}


@pytest.mark.security
@pytest.mark.security
@pytest.mark.parametrize("field", ["status", "attempts"])
def test_ledger_state_machine_fields_cannot_be_injected(plan: ProgrammingPlan, field: str) -> None:
    led = ExecutionLedger.start("exec-1", plan, "apr-1")
    value = {"status": OperationStatus.OK, "attempts": 0}[field]
    with pytest.raises(IllegalTransition, match="managed by the state machine"):
        led.transition("op-001", OperationStatus.IN_PROGRESS, **{field: value})
    assert led.entry("op-001").status is OperationStatus.PENDING


def test_ledger_op_id_cannot_be_rewritten(plan: ProgrammingPlan) -> None:
    led = ExecutionLedger.start("exec-1", plan, "apr-1")
    with pytest.raises(TypeError):  # positional parameter: Python itself rejects a second op_id
        led.transition("op-001", OperationStatus.IN_PROGRESS, **{"op_id": "op-002"})  # type: ignore[misc]


def test_ledger_evidence_fields_are_validated(plan: ProgrammingPlan) -> None:
    led = ExecutionLedger.start("exec-1", plan, "apr-1")
    with pytest.raises(ValidationError):
        led.transition("op-001", OperationStatus.IN_PROGRESS, read_before_digest="not-a-digest")
    ok = led.transition("op-001", OperationStatus.IN_PROGRESS, read_before_digest="b" * 64, fencing_token=3)
    assert ok.entry("op-001").fencing_token == 3


def test_revert_ids_stay_unique_for_long_op_ids() -> None:
    a = _op(op_id="x" * 125 + "aaa", key_event=KeyEvent(module_id="mod-a01", input_index=1, event=KeyEventKind.HOLD))
    b = _op(op_id="x" * 125 + "bbb", key_event=KeyEvent(module_id="mod-a01", input_index=2, event=KeyEventKind.HOLD))
    p = _plan((a, b), pilot_op_id=a.op_id)
    led = ExecutionLedger.start("e", p, "apr")
    for op_id in (a.op_id, b.op_id):
        led = led.transition(op_id, OperationStatus.IN_PROGRESS).transition(op_id, OperationStatus.OK)
    ids = [o.op_id for o in revert_operations(p, led)]
    assert len(set(ids)) == 2
    assert all(len(i) <= 128 for i in ids)
