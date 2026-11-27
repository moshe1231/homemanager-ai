"""Approval records (ADR-0005, ADR-0006, SECURITY §13.6).

SP01 defines the *record* and the rules the policy checks. Issuing records (factor
verification, atomic consumption, storage) is the broker's Approval Service (SP02,
BL-207); a record is only trustworthy if it comes from that service's own store, never
from a client. Until then the policy treats every record as input to verify, not as proof.

Extensibility (Gate A directive): ``channel`` and ``factor`` are open enums validated
against a closed set of qualified implementations. New independent channels/factors require
explicit qualification and code/ADR changes, not configuration alone (ADR-0014). CHAT is
retained only to explicitly deny old/untrusted records; WEB is future, unqualified.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import StrictInt, model_validator

from hermes_homemanager.domain.effects import Level
from hermes_homemanager.domain.types import EpochSeconds, FrozenModel, Identifier, Sha256Hex

__all__ = ["ApprovalChannel", "ApprovalFactor", "ApprovalRecord", "ApprovalStatus", "OperatorIdentity"]

MAX_APPROVAL_VALIDITY_S = 3600


class ApprovalChannel(StrEnum):
    LOCAL_CLI = "local_cli"  # `hhm approve` on the broker host, outside Hermes (always available)
    CHAT = "chat"  # rejected regardless of configuration (ADR-0014); never an approval channel
    WEB = "web"  # future independent approval page (passkeys), ADR-0006 alternative 4


class ApprovalFactor(StrEnum):
    TOTP = "totp"
    PASSKEY = "passkey"  # future


class ApprovalStatus(StrEnum):
    PENDING = "pending"
    CONSUMED = "consumed"
    REVOKED = "revoked"
    EXPIRED = "expired"


class OperatorIdentity(FrozenModel):
    """Who approved, as authenticated by the channel (never derived from message text)."""

    kind: Identifier  # "os_user" | "platform"
    issuer: Identifier  # "unix" | "telegram" | ...
    subject_digest: Sha256Hex  # sha256 of the uid / platform user id (minimisation, ADR-0011)


class ApprovalRecord(FrozenModel):
    approval_id: Identifier
    operator_id: Identifier
    identity: OperatorIdentity
    channel: ApprovalChannel
    factor: ApprovalFactor
    system_digest: Sha256Hex
    plan_hash: Sha256Hex
    scope_digest: Sha256Hex
    reference_snapshot_digest: Sha256Hex
    level: Level
    issued_at: EpochSeconds
    expires_at: EpochSeconds
    nonce: Sha256Hex
    factor_counter: StrictInt
    status: ApprovalStatus = ApprovalStatus.PENDING
    consumed_by: Identifier | None = None

    @model_validator(mode="after")
    def _coherent(self) -> ApprovalRecord:
        if self.expires_at <= self.issued_at:
            raise ValueError("approval must expire after it is issued")
        if self.expires_at - self.issued_at > MAX_APPROVAL_VALIDITY_S:
            raise ValueError(f"approval validity cannot exceed {MAX_APPROVAL_VALIDITY_S} seconds")
        if self.level not in (Level.L2, Level.L3):
            raise ValueError("approvals exist only for L2 or L3 plans")
        if (self.status is ApprovalStatus.CONSUMED) != (self.consumed_by is not None):
            raise ValueError("consumed_by is set exactly when the approval is consumed")
        if self.factor_counter < 0:
            raise ValueError("factor_counter must be non-negative")
        return self
