"""Policy decision function (ADR-0008, SECURITY §5-§6, §13.3).

``decide`` is a pure function: same inputs, same decision; no I/O, no clock reads, no
globals besides the immutable default catalog. Every branch either returns an explicit
``Allow`` or a ``Deny`` with a stable reason. Anything not explicitly allowed is denied.

Inputs that come from a client (the plugin, MCP, a CLI) are *claims*; the broker (SP02)
must load ``plan`` and ``approval`` from its own store by hash/id before calling ``decide``.
Nothing here depends on the Hermes approval mode or YOLO.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import StrictBool, field_validator

from hermes_homemanager.domain.approval import ApprovalChannel, ApprovalRecord, ApprovalStatus
from hermes_homemanager.domain.effects import WRITE_EFFECT_CLASSES, EffectClass
from hermes_homemanager.domain.plan import ProgrammingPlan
from hermes_homemanager.domain.system import SystemIdentity
from hermes_homemanager.domain.types import EpochSeconds, FrozenModel, Identifier
from hermes_homemanager.policy.catalog import DEFAULT_CATALOG, OperationCatalog
from hermes_homemanager.policy.grants import GrantSet

__all__ = ["Decision", "DenyReason", "DeploymentMode", "PolicyConfig", "PolicyRequest", "decide"]


class DeploymentMode(StrEnum):
    DEV = "dev"  # simulator only
    SINGLE_USER = "single_user"  # broker runs as the agent's OS user: no real writes
    ISOLATED = "isolated"  # broker runs as its own OS user


class DenyReason(StrEnum):
    UNKNOWN_OPERATION = "UNKNOWN_OPERATION"
    NOT_AVAILABLE = "NOT_AVAILABLE"
    FORBIDDEN_EFFECT = "FORBIDDEN_EFFECT"
    ANONYMOUS = "ANONYMOUS"
    NO_GRANT = "NO_GRANT"
    TARGET_MISMATCH = "TARGET_MISMATCH"
    PLAN_REQUIRED = "PLAN_REQUIRED"
    PLAN_LEVEL_MISMATCH = "PLAN_LEVEL_MISMATCH"
    OPERATION_NOT_IN_PLAN = "OPERATION_NOT_IN_PLAN"
    APPROVAL_REQUIRED = "APPROVAL_REQUIRED"
    APPROVAL_NOT_CONSUMED = "APPROVAL_NOT_CONSUMED"
    APPROVAL_OTHER_EXECUTION = "APPROVAL_OTHER_EXECUTION"
    APPROVAL_EXPIRED = "APPROVAL_EXPIRED"
    APPROVAL_PLAN_MISMATCH = "APPROVAL_PLAN_MISMATCH"
    APPROVAL_OPERATOR_MISMATCH = "APPROVAL_OPERATOR_MISMATCH"
    APPROVAL_CHANNEL_DISABLED = "APPROVAL_CHANNEL_DISABLED"
    REAL_WRITE_NOT_ISOLATED = "REAL_WRITE_NOT_ISOLATED"
    DEV_MODE_REAL_TARGET = "DEV_MODE_REAL_TARGET"


class Decision(FrozenModel):
    allowed: StrictBool
    reason: DenyReason | None = None
    operation_id: str
    effect_class: EffectClass

    @classmethod
    def allow(cls, operation_id: str, effect: EffectClass) -> Decision:
        return cls(allowed=True, operation_id=operation_id, effect_class=effect)

    @classmethod
    def deny(cls, operation_id: str, effect: EffectClass, reason: DenyReason) -> Decision:
        return cls(allowed=False, reason=reason, operation_id=operation_id, effect_class=effect)


class PolicyConfig(FrozenModel):
    mode: DeploymentMode
    target_is_simulator: StrictBool
    enabled_approval_channels: frozenset[ApprovalChannel] = frozenset({ApprovalChannel.LOCAL_CLI})
    """Only the independent local CLI is qualified. CHAT cannot be enabled (ADR-0014).

    WEB remains representable in records for future evolution, but qualification requires a
    deliberate code/ADR change, not a configuration switch.
    """

    @field_validator("enabled_approval_channels")
    @classmethod
    def _qualified_channels(cls, value: frozenset[ApprovalChannel]) -> frozenset[ApprovalChannel]:
        if not value <= {ApprovalChannel.LOCAL_CLI}:
            raise ValueError("unqualified approval channel")
        return value


class PolicyRequest(FrozenModel):
    operator_id: Identifier | None
    """Operator resolved by the broker from an authenticated identity; ``None`` = anonymous."""
    operation_id: str
    target: SystemIdentity
    """Complete target resolved from the broker registry; client-declared origins are not authoritative."""
    now: EpochSeconds
    plan: ProgrammingPlan | None = None
    op_id: Identifier | None = None
    execution_id: Identifier | None = None
    """Execution performing the write; must be the one that consumed the approval."""
    approval: ApprovalRecord | None = None


def decide(
    req: PolicyRequest,
    grants: GrantSet,
    config: PolicyConfig,
    catalog: OperationCatalog = DEFAULT_CATALOG,
) -> Decision:
    entry = catalog.get(req.operation_id)
    if entry is None:
        return Decision.deny(req.operation_id, EffectClass.UNKNOWN, DenyReason.UNKNOWN_OPERATION)
    effect = entry.effect_class
    op = req.operation_id
    if effect not in WRITE_EFFECT_CLASSES and effect is not EffectClass.READ:
        # Unreachable with a validated catalog; kept as defence in depth.
        return Decision.deny(op, effect, DenyReason.FORBIDDEN_EFFECT)
    if not entry.available:
        return Decision.deny(op, effect, DenyReason.NOT_AVAILABLE)
    if req.operator_id is None:
        return Decision.deny(op, effect, DenyReason.ANONYMOUS)
    if config.mode is DeploymentMode.DEV and not config.target_is_simulator:
        return Decision.deny(op, effect, DenyReason.DEV_MODE_REAL_TARGET)

    levels = grants.levels(req.operator_id, req.target.digest, req.now)
    if entry.min_level not in levels:
        return Decision.deny(op, effect, DenyReason.NO_GRANT)

    if effect is EffectClass.READ:
        return Decision.allow(op, effect)

    # ---- writes (CONFIG_WRITE -> L2, REGISTRY_WRITE -> L3) ----
    if config.mode is not DeploymentMode.ISOLATED and not config.target_is_simulator:
        return Decision.deny(op, effect, DenyReason.REAL_WRITE_NOT_ISOLATED)
    plan = req.plan
    if plan is None or req.op_id is None:
        return Decision.deny(op, effect, DenyReason.PLAN_REQUIRED)
    if plan.target.digest != req.target.digest:
        return Decision.deny(op, effect, DenyReason.TARGET_MISMATCH)
    if plan.level is not entry.min_level:
        return Decision.deny(op, effect, DenyReason.PLAN_LEVEL_MISMATCH)
    plan_op = next((o for o in plan.operations if o.op_id == req.op_id), None)
    if plan_op is None or plan_op.operation != op or plan_op.effect_class is not effect:
        return Decision.deny(op, effect, DenyReason.OPERATION_NOT_IN_PLAN)

    approval = req.approval
    if approval is None:
        return Decision.deny(op, effect, DenyReason.APPROVAL_REQUIRED)
    if (
        approval.channel is not ApprovalChannel.LOCAL_CLI
        or not isinstance(config.enabled_approval_channels, frozenset)
        or not config.enabled_approval_channels <= {ApprovalChannel.LOCAL_CLI}
        or approval.channel not in config.enabled_approval_channels
    ):
        # Invariant, not a configurable default: deny unsafe/unqualified channels even when
        # a caller bypasses model validation (e.g. model_copy/model_construct).
        return Decision.deny(op, effect, DenyReason.APPROVAL_CHANNEL_DISABLED)
    if approval.status is not ApprovalStatus.CONSUMED:
        # Execution consumes the approval atomically before the first write (SECURITY §13.6);
        # a write under a pending/revoked/expired record is never allowed.
        return Decision.deny(op, effect, DenyReason.APPROVAL_NOT_CONSUMED)
    if req.execution_id is None or approval.consumed_by != req.execution_id:
        # A consumed approval authorizes exactly the execution that consumed it.
        return Decision.deny(op, effect, DenyReason.APPROVAL_OTHER_EXECUTION)
    if req.now >= approval.expires_at or req.now < approval.issued_at:
        return Decision.deny(op, effect, DenyReason.APPROVAL_EXPIRED)
    if approval.operator_id != req.operator_id:
        return Decision.deny(op, effect, DenyReason.APPROVAL_OPERATOR_MISMATCH)
    if (
        approval.plan_hash != plan.plan_hash
        or approval.scope_digest != plan.scope_digest
        or approval.system_digest != plan.target.digest
        or approval.reference_snapshot_digest != plan.reference_snapshot_digest
        or approval.level is not plan.level
    ):
        return Decision.deny(op, effect, DenyReason.APPROVAL_PLAN_MISMATCH)
    return Decision.allow(op, effect)
