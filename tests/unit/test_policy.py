"""POL-01..09 and APR (policy side): deterministic, default-deny Policy Engine (ADR-0008).

Every DenyReason has at least one test; the single Allow path for writes is tested with all
conditions met, and then each condition is broken one at a time.
"""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import ValidationError

from hermes_homemanager.domain import ActionList, EffectClass, Level, ProgrammingPlan, SystemSnapshot
from hermes_homemanager.domain.approval import (
    ApprovalChannel,
    ApprovalFactor,
    ApprovalRecord,
    ApprovalStatus,
    OperatorIdentity,
)
from hermes_homemanager.fixtures import synthetic_identity
from hermes_homemanager.policy import (
    DEFAULT_CATALOG,
    CatalogEntry,
    DenyReason,
    DeploymentMode,
    Grant,
    GrantSet,
    OperationCatalog,
    PolicyConfig,
    PolicyRequest,
    decide,
)
from tests.conftest import NOW, make_plan

pytestmark = pytest.mark.security

ALICE, BOB = "op-alice", "op-bob"
WRITE_OP = "keyevent.actions.replace"
ISOLATED_REAL = PolicyConfig(mode=DeploymentMode.ISOLATED, target_is_simulator=False)
SIM = PolicyConfig(mode=DeploymentMode.DEV, target_is_simulator=True)


@pytest.fixture
def plan(system_a: tuple) -> ProgrammingPlan:  # type: ignore[type-arg]
    inv, state = system_a
    snap = SystemSnapshot.build(inv.system, NOW, {k: state.get(k, ActionList()) for k in inv.key_events()})
    return make_plan(inv, state, snap.digest)


def grants(*levels: Level, operator: str = ALICE, system: str = "SYS-DEMO-A", **kw: object) -> GrantSet:
    identity = synthetic_identity("A").model_copy(update={"system_code": system})
    return GrantSet(Grant(operator_id=operator, system_digest=identity.digest, level=lv, **kw) for lv in levels)  # type: ignore[arg-type]


def approval_for(plan: ProgrammingPlan, **over: object) -> ApprovalRecord:
    base: dict[str, object] = {
        "approval_id": "apr-1",
        "operator_id": ALICE,
        "identity": OperatorIdentity(kind="os_user", issuer="unix", subject_digest="c" * 64),
        "channel": ApprovalChannel.LOCAL_CLI,
        "factor": ApprovalFactor.TOTP,
        "system_digest": plan.target.digest,
        "plan_hash": plan.plan_hash,
        "scope_digest": plan.scope_digest,
        "reference_snapshot_digest": plan.reference_snapshot_digest,
        "level": plan.level,
        "issued_at": NOW - 60,
        "expires_at": NOW + 1740,
        "nonce": "d" * 64,
        "factor_counter": 7,
        "status": ApprovalStatus.CONSUMED,
        "consumed_by": "exec-1",
    }
    base.update(over)
    return ApprovalRecord(**base)  # type: ignore[arg-type]


def write_req(p: ProgrammingPlan, **over: object) -> PolicyRequest:
    plan = p
    base: dict[str, object] = {
        "operator_id": ALICE,
        "operation_id": WRITE_OP,
        "target": plan.target,
        "now": NOW,
        "plan": plan,
        "op_id": "op-001",
        "execution_id": "exec-1",
        "approval": approval_for(plan),
    }
    base.update(over)
    return PolicyRequest(**base)  # type: ignore[arg-type]


def read_req(op: str = "inventory.read", operator: str | None = ALICE, **over: object) -> PolicyRequest:
    return PolicyRequest(operator_id=operator, operation_id=op, target=synthetic_identity("A"), now=NOW, **over)  # type: ignore[arg-type]


FULL = (Level.L1, Level.L2)


# ---- POL-01 default deny ---------------------------------------------------------------
def test_pol01_no_grant_denies_everything() -> None:
    for entry in DEFAULT_CATALOG.entries():
        if not entry.available:
            continue
        d = decide(read_req(entry.operation_id), GrantSet([]), ISOLATED_REAL)
        assert not d.allowed
        assert d.reason in (DenyReason.NO_GRANT, DenyReason.PLAN_REQUIRED, DenyReason.REAL_WRITE_NOT_ISOLATED)


def test_pol01_anonymous_is_denied_even_with_grants() -> None:
    d = decide(read_req(operator=None), grants(Level.L1, operator=ALICE), ISOLATED_REAL)
    assert (d.allowed, d.reason) == (False, DenyReason.ANONYMOUS)


# ---- POL-02 levels -------------------------------------------------------------------
def test_pol02_l0_reads_summaries_but_not_details() -> None:
    g = grants(Level.L0)
    assert decide(read_req("systems.list"), g, ISOLATED_REAL).allowed
    d = decide(read_req("inventory.read"), g, ISOLATED_REAL)
    assert (d.allowed, d.reason) == (False, DenyReason.NO_GRANT)


def test_pol02_l1_includes_l0() -> None:
    g = grants(Level.L1)
    assert decide(read_req("systems.list"), g, ISOLATED_REAL).allowed
    assert decide(read_req("inventory.read"), g, ISOLATED_REAL).allowed


# ---- POL-03 L2 does not grant L3 or L4; L3 does not grant L2 ----------------------------
def test_pol03_independent_levels() -> None:
    gs = grants(Level.L1, Level.L2)
    assert gs.levels(ALICE, synthetic_identity("A").digest, NOW) == {Level.L0, Level.L1, Level.L2}
    gs3 = grants(Level.L1, Level.L3)
    assert gs3.levels(ALICE, synthetic_identity("A").digest, NOW) == {Level.L0, Level.L1, Level.L3}
    # L2 or L3 without L1 grants nothing beyond what is held (and no write).
    assert grants(Level.L2).levels(ALICE, synthetic_identity("A").digest, NOW) == frozenset()
    assert grants(Level.L3, Level.L0).levels(ALICE, synthetic_identity("A").digest, NOW) == {Level.L0}


def test_pol03_l3_grant_does_not_allow_l2_write(plan: ProgrammingPlan) -> None:
    d = decide(write_req(plan), grants(Level.L1, Level.L3), ISOLATED_REAL)
    assert (d.allowed, d.reason) == (False, DenyReason.NO_GRANT)


def test_pol03_l4_grants_cannot_exist() -> None:
    with pytest.raises(ValidationError, match="L4"):
        Grant(operator_id=ALICE, system_digest=synthetic_identity("A").digest, level=Level.L4)


# ---- POL-04 / PHY-01 catalog --------------------------------------------------------
def test_pol04_unknown_operations_are_denied() -> None:
    for op in ("scene.run", "device.command", "module.identify", "system.restore", "", "keyevent.actions.replace "):
        d = decide(read_req(op), grants(Level.L1, Level.L2, Level.L3), ISOLATED_REAL)
        assert (d.allowed, d.reason, d.effect_class) == (False, DenyReason.UNKNOWN_OPERATION, EffectClass.UNKNOWN)


def test_phy01_default_catalog_has_no_actuation_or_forbidden_effects() -> None:
    assert DEFAULT_CATALOG.effect_classes() <= {EffectClass.READ, EffectClass.CONFIG_WRITE, EffectClass.REGISTRY_WRITE}
    assert all(e.min_level is not Level.L4 for e in DEFAULT_CATALOG.entries())


@pytest.mark.parametrize(
    "effect", [EffectClass.ACTUATE, EffectClass.SYSTEM_CRITICAL, EffectClass.COMMERCIAL, EffectClass.UNKNOWN]
)
def test_phy01_catalog_rejects_forbidden_entries(effect: EffectClass) -> None:
    with pytest.raises(ValidationError, match="not allowed in the catalog"):
        CatalogEntry(
            operation_id="x.y",
            effect_class=effect,
            min_level=Level.L2,
            requires_plan=True,
            reversible=False,
            available=True,
            description="x",
        )


@pytest.mark.parametrize(
    ("effect", "level", "plan"),
    [
        (EffectClass.READ, Level.L2, False),
        (EffectClass.READ, Level.L1, True),
        (EffectClass.CONFIG_WRITE, Level.L3, True),
        (EffectClass.CONFIG_WRITE, Level.L2, False),
        (EffectClass.REGISTRY_WRITE, Level.L2, True),
        (EffectClass.CONFIG_WRITE, Level.L4, True),
    ],
)
def test_catalog_entry_coherence(effect: EffectClass, level: Level, plan: bool) -> None:
    with pytest.raises(ValidationError):
        CatalogEntry(
            operation_id="x.y",
            effect_class=effect,
            min_level=level,
            requires_plan=plan,
            reversible=True,
            available=True,
            description="x",
        )


def test_catalog_rejects_duplicates_and_is_immutable() -> None:
    e = DEFAULT_CATALOG.get("systems.list")
    assert e is not None
    with pytest.raises(ValueError, match="duplicate"):
        OperationCatalog([e, e])
    assert "systems.list" in DEFAULT_CATALOG
    assert len(DEFAULT_CATALOG) == len(DEFAULT_CATALOG.entries())
    with pytest.raises(TypeError):
        DEFAULT_CATALOG._entries["evil"] = e  # type: ignore[index]


def test_pol04_not_available_entries_are_denied() -> None:
    d = decide(read_req("logs.read"), grants(Level.L1), ISOLATED_REAL)
    assert (d.allowed, d.reason) == (False, DenyReason.NOT_AVAILABLE)


def test_forbidden_effect_defence_in_depth() -> None:
    # A hand-built catalog bypassing validation must still be denied by decide().
    bad = CatalogEntry.model_construct(
        operation_id="evil.actuate",
        effect_class=EffectClass.ACTUATE,
        min_level=Level.L2,
        requires_plan=True,
        reversible=False,
        available=True,
        description="x",
    )
    cat = OperationCatalog([bad])
    d = decide(read_req("evil.actuate"), grants(Level.L1, Level.L2), ISOLATED_REAL, cat)
    assert (d.allowed, d.reason) == (False, DenyReason.FORBIDDEN_EFFECT)


# ---- POL-05 per-system grants, POL-08 expiry, revocation ----------------------------
def test_pol05_grants_are_per_system() -> None:
    g = grants(Level.L1, system="SYS-DEMO-B")
    assert not decide(read_req(), g, ISOLATED_REAL).allowed
    assert g.systems(ALICE, NOW) == (synthetic_identity("A").model_copy(update={"system_code": "SYS-DEMO-B"}).digest,)


def test_pol05_grants_are_per_operator() -> None:
    assert not decide(read_req(operator=BOB), grants(Level.L1, operator=ALICE), ISOLATED_REAL).allowed


def test_pol08_expired_and_revoked_grants_are_ignored() -> None:
    assert not decide(read_req(), grants(Level.L1, expires_at=NOW), ISOLATED_REAL).allowed
    assert decide(read_req(), grants(Level.L1, expires_at=NOW + 1), ISOLATED_REAL).allowed
    assert not decide(read_req(), grants(Level.L1, revoked=True), ISOLATED_REAL).allowed


# ---- deployment modes ------------------------------------------------------------------
def test_dev_mode_never_touches_a_real_target() -> None:
    cfg = PolicyConfig(mode=DeploymentMode.DEV, target_is_simulator=False)
    d = decide(read_req(), grants(Level.L1), cfg)
    assert (d.allowed, d.reason) == (False, DenyReason.DEV_MODE_REAL_TARGET)


def test_single_user_mode_allows_real_reads_but_never_real_writes(plan: ProgrammingPlan) -> None:
    cfg = PolicyConfig(mode=DeploymentMode.SINGLE_USER, target_is_simulator=False)
    assert decide(read_req(), grants(Level.L1), cfg).allowed
    d = decide(write_req(plan), grants(*FULL), cfg)
    assert (d.allowed, d.reason) == (False, DenyReason.REAL_WRITE_NOT_ISOLATED)


# ---- writes: the single allow path and each broken condition -------------------------
def test_write_allowed_only_with_everything_in_place(plan: ProgrammingPlan) -> None:
    assert decide(write_req(plan), grants(*FULL), ISOLATED_REAL).allowed
    assert decide(write_req(plan), grants(*FULL), SIM).allowed


def test_write_without_plan_or_op_id(plan: ProgrammingPlan) -> None:
    for over in ({"plan": None}, {"op_id": None}):
        d = decide(write_req(plan, **over), grants(*FULL), ISOLATED_REAL)
        assert (d.allowed, d.reason) == (False, DenyReason.PLAN_REQUIRED)


def test_write_target_mismatch(plan: ProgrammingPlan) -> None:
    other = synthetic_identity("A").model_copy(update={"login": "x"})
    # Grant the requested identity explicitly so this still reaches the plan/target mismatch check.
    g = GrantSet(Grant(operator_id=ALICE, system_digest=other.digest, level=lv) for lv in FULL)
    d = decide(write_req(plan, target=other), g, ISOLATED_REAL)
    assert (d.allowed, d.reason) == (False, DenyReason.TARGET_MISMATCH)


def test_write_operation_not_in_plan(plan: ProgrammingPlan) -> None:
    d = decide(write_req(plan, op_id="op-999"), grants(*FULL), ISOLATED_REAL)
    assert (d.allowed, d.reason) == (False, DenyReason.OPERATION_NOT_IN_PLAN)


def test_write_plan_level_mismatch(plan: ProgrammingPlan) -> None:
    cat = OperationCatalog(
        [
            CatalogEntry(
                operation_id=WRITE_OP,
                effect_class=EffectClass.REGISTRY_WRITE,
                min_level=Level.L3,
                requires_plan=True,
                reversible=True,
                available=True,
                description="x",
            )
        ]
    )
    d = decide(write_req(plan), grants(Level.L1, Level.L3), ISOLATED_REAL, cat)
    assert (d.allowed, d.reason) == (False, DenyReason.PLAN_LEVEL_MISMATCH)


def test_apr01_write_without_approval(plan: ProgrammingPlan) -> None:
    d = decide(write_req(plan, approval=None), grants(*FULL), ISOLATED_REAL)
    assert (d.allowed, d.reason) == (False, DenyReason.APPROVAL_REQUIRED)


@pytest.mark.parametrize("status", [ApprovalStatus.PENDING, ApprovalStatus.REVOKED, ApprovalStatus.EXPIRED])
def test_apr_approval_must_be_consumed_by_this_execution(plan: ProgrammingPlan, status: ApprovalStatus) -> None:
    d = decide(
        write_req(plan, approval=approval_for(plan, status=status, consumed_by=None)), grants(*FULL), ISOLATED_REAL
    )
    assert (d.allowed, d.reason) == (False, DenyReason.APPROVAL_NOT_CONSUMED)


def test_apr04_expired_or_not_yet_valid_approval(plan: ProgrammingPlan) -> None:
    for now in (NOW + 1740, NOW + 5000, NOW - 61):
        d = decide(write_req(plan, now=now), grants(*FULL), ISOLATED_REAL)
        assert (d.allowed, d.reason) == (False, DenyReason.APPROVAL_EXPIRED)


def test_apr07_other_operator_cannot_use_an_approval(plan: ProgrammingPlan) -> None:
    g = GrantSet([*grants(*FULL)._grants, *grants(*FULL, operator=BOB)._grants])
    d = decide(write_req(plan, operator_id=BOB), g, ISOLATED_REAL)
    assert (d.allowed, d.reason) == (False, DenyReason.APPROVAL_OPERATOR_MISMATCH)


@pytest.mark.parametrize("field", ["plan_hash", "scope_digest", "system_digest", "reference_snapshot_digest"])
def test_apr02_apr08_approval_bound_to_exact_plan_scope_and_system(plan: ProgrammingPlan, field: str) -> None:
    d = decide(write_req(plan, approval=approval_for(plan, **{field: "e" * 64})), grants(*FULL), ISOLATED_REAL)
    assert (d.allowed, d.reason) == (False, DenyReason.APPROVAL_PLAN_MISMATCH)


def test_apr03_changed_plan_invalidates_previous_approval(plan: ProgrammingPlan) -> None:
    old_approval = approval_for(plan)
    changed = plan.model_copy(update={"requested_validity_s": 1200})
    d = decide(write_req(changed, approval=old_approval), grants(*FULL), ISOLATED_REAL)
    assert (d.allowed, d.reason) == (False, DenyReason.APPROVAL_PLAN_MISMATCH)


def test_apr_level_mismatch_in_approval(plan: ProgrammingPlan) -> None:
    d = decide(write_req(plan, approval=approval_for(plan, level=Level.L3)), grants(*FULL), ISOLATED_REAL)
    assert (d.allowed, d.reason) == (False, DenyReason.APPROVAL_PLAN_MISMATCH)


def test_chat_approvals_cannot_be_reenabled(plan: ProgrammingPlan) -> None:
    """ADR-0014: CHAT is unavailable even with an unvalidated configuration."""
    assert (
        ApprovalChannel.CHAT
        not in PolicyConfig(mode=DeploymentMode.ISOLATED, target_is_simulator=False).enabled_approval_channels
    )
    d = decide(write_req(plan, approval=approval_for(plan, channel=ApprovalChannel.CHAT)), grants(*FULL), ISOLATED_REAL)
    assert (d.allowed, d.reason) == (False, DenyReason.APPROVAL_CHANNEL_DISABLED)
    enabled = ISOLATED_REAL.model_copy(update={"enabled_approval_channels": frozenset({ApprovalChannel.CHAT})})
    denied = decide(write_req(plan, approval=approval_for(plan, channel=ApprovalChannel.CHAT)), grants(*FULL), enabled)
    assert (denied.allowed, denied.reason) == (False, DenyReason.APPROVAL_CHANNEL_DISABLED)


@pytest.mark.parametrize("channel", [ApprovalChannel.CHAT, ApprovalChannel.WEB, "unknown"])
def test_r01_configuration_rejects_unqualified_channels(channel: str) -> None:
    with pytest.raises(ValidationError):
        PolicyConfig(mode=DeploymentMode.ISOLATED, target_is_simulator=False, enabled_approval_channels={channel})


@pytest.mark.parametrize("enabled", [frozenset({ApprovalChannel.WEB}), None, {"chat": True}])
def test_r01_invalid_configuration_fails_closed(plan: ProgrammingPlan, enabled: object) -> None:
    cfg = ISOLATED_REAL.model_copy(update={"enabled_approval_channels": enabled})
    request = write_req(plan, approval=approval_for(plan, channel=ApprovalChannel.WEB))
    denied = decide(request, grants(*FULL), cfg)
    assert (denied.allowed, denied.reason) == (False, DenyReason.APPROVAL_CHANNEL_DISABLED)


def test_local_cli_approval_is_always_available_by_default() -> None:
    assert (
        ApprovalChannel.LOCAL_CLI
        in PolicyConfig(mode=DeploymentMode.ISOLATED, target_is_simulator=False).enabled_approval_channels
    )


# ---- POL-09 / property: determinism and monotonicity -----------------------------------
@settings(max_examples=200, deadline=None)
@given(
    st.sampled_from([e.operation_id for e in DEFAULT_CATALOG.entries()] + ["unknown.op", "scene.run"]),
    st.sets(st.sampled_from([Level.L0, Level.L1, Level.L2, Level.L3])),
    st.sampled_from(list(DeploymentMode)),
    st.booleans(),
)
def test_decide_is_deterministic_and_reads_never_need_more_than_l1(
    op: str, levels: set[Level], mode: DeploymentMode, is_sim: bool
) -> None:
    g = grants(*levels)
    cfg = PolicyConfig(mode=mode, target_is_simulator=is_sim)
    r = read_req(op)
    d1, d2 = decide(r, g, cfg), decide(r, g, cfg)
    assert d1 == d2
    entry = DEFAULT_CATALOG.get(op)
    if d1.allowed:
        assert entry is not None
        assert entry.available
        assert entry.effect_class is EffectClass.READ  # a write never passes without a plan
        assert Level.L1 in levels or (Level.L0 in levels and entry.min_level is Level.L0)


def test_decision_is_never_allowed_for_writes_without_plan_even_with_all_levels() -> None:
    for e in DEFAULT_CATALOG.entries():
        if e.effect_class is EffectClass.READ or not e.available:
            continue
        d = decide(read_req(e.operation_id), grants(Level.L1, Level.L2, Level.L3), SIM)
        assert (d.allowed, d.reason) == (False, DenyReason.PLAN_REQUIRED)


def test_catalog_write_helper_rejects_non_write_effects() -> None:
    from hermes_homemanager.policy.catalog import _write

    with pytest.raises(ValueError, match="not a write effect"):
        _write("x.y", EffectClass.READ, "x", available=True)


@pytest.mark.parametrize("execution_id", [None, "exec-2"])
def test_apr05_consumed_approval_only_authorizes_the_consuming_execution(
    plan: ProgrammingPlan, execution_id: str | None
) -> None:
    """A consumed approval cannot be replayed by another execution (or by a request without one)."""
    d = decide(write_req(plan, execution_id=execution_id), grants(*FULL), ISOLATED_REAL)
    assert (d.allowed, d.reason) == (False, DenyReason.APPROVAL_OTHER_EXECUTION)


@pytest.mark.parametrize("operation", ["systems.describe", "inventory.read", "snapshot.take"])
def test_r08_same_code_other_origin_does_not_inherit_read_or_planning_access(operation: str) -> None:
    request = read_req(operation)
    other = request.target.model_copy(update={"origin": "https://other.synthetic.invalid"})
    denied = decide(request.model_copy(update={"target": other}), grants(*FULL), ISOLATED_REAL)
    assert (denied.allowed, denied.reason) == (False, DenyReason.NO_GRANT)


def test_r08_same_code_other_origin_plan_and_approval_do_not_inherit_write_access(plan: ProgrammingPlan) -> None:
    other = plan.target.model_copy(update={"origin": "https://other.synthetic.invalid"})
    other_plan = plan.model_copy(update={"target": other})
    # Even a coherent plan and a consumed approval for the other identity cannot extend a grant.
    request = write_req(other_plan)
    assert request.approval is not None
    assert request.approval.system_digest == other.digest
    denied = decide(request, grants(*FULL), ISOLATED_REAL)
    assert (denied.allowed, denied.reason) == (False, DenyReason.NO_GRANT)


def test_r08_bare_system_code_is_not_a_grant_identity() -> None:
    with pytest.raises(ValidationError):
        Grant(operator_id=ALICE, system_code="SYS-DEMO-A", level=Level.L1)


@pytest.mark.parametrize("enabled", [None, {"local_cli": True}, frozenset({ApprovalChannel.CHAT}), frozenset()])
def test_r01_invalid_config_cannot_allow_even_local_cli(plan: ProgrammingPlan, enabled: object) -> None:
    cfg = ISOLATED_REAL.model_copy(update={"enabled_approval_channels": enabled})
    denied = decide(write_req(plan), grants(*FULL), cfg)
    assert (denied.allowed, denied.reason) == (False, DenyReason.APPROVAL_CHANNEL_DISABLED)


@pytest.mark.parametrize(
    "field,value", [("login", "different"), ("integrator_account", "different"), ("interface_version", "different")]
)
def test_r08_full_identity_changes_require_new_grants(field: str, value: str) -> None:
    request = read_req()
    other = request.target.model_copy(update={field: value})
    assert not grants(*FULL).has(ALICE, other.digest, Level.L1, NOW)
    assert not decide(request.model_copy(update={"target": other}), grants(*FULL), ISOLATED_REAL).allowed


def test_r08_new_identity_can_only_be_authorized_by_explicit_full_grant(plan: ProgrammingPlan) -> None:
    other = plan.target.model_copy(update={"origin": "https://other.synthetic.invalid"})
    explicit = GrantSet(Grant(operator_id=ALICE, system_digest=other.digest, level=lv) for lv in FULL)
    other_plan = plan.model_copy(update={"target": other})
    assert decide(write_req(other_plan), explicit, ISOLATED_REAL).allowed
    # L1 of the original identity does not combine with L2 on the other identity.
    split = GrantSet(
        [
            Grant(operator_id=ALICE, system_digest=plan.target.digest, level=Level.L1),
            Grant(operator_id=ALICE, system_digest=other.digest, level=Level.L2),
        ]
    )
    assert not decide(write_req(other_plan), split, ISOLATED_REAL).allowed
