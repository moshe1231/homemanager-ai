"""Grants: operator x system x level (ADR-0008, SECURITY §5).

Rules encoded here (and nowhere else):

* no grant -> no access (default deny);
* ``L1`` includes ``L0``;
* ``L2``, ``L3`` and ``L4`` are independent grants; each additionally requires ``L1`` on the same
  system; none implies another;
* ``L4`` grants are rejected at construction time: L4 is not implemented;
* grants may expire; an expired or revoked grant is ignored.
"""

from __future__ import annotations

from collections.abc import Iterable

from pydantic import StrictBool, model_validator

from hermes_homemanager.domain.effects import Level
from hermes_homemanager.domain.types import EpochSeconds, FrozenModel, Identifier, Sha256Hex

__all__ = ["Grant", "GrantSet"]


class Grant(FrozenModel):
    operator_id: Identifier
    system_digest: Sha256Hex
    """Digest of the complete identity resolved by the broker registry, never a client-supplied origin/code."""
    level: Level
    expires_at: EpochSeconds | None = None
    revoked: StrictBool = False

    @model_validator(mode="after")
    def _no_l4(self) -> Grant:
        if self.level is Level.L4:
            raise ValueError("L4 (physical control) grants are not supported")
        return self

    def active(self, now: int) -> bool:
        return not self.revoked and (self.expires_at is None or now < self.expires_at)


class GrantSet:
    def __init__(self, grants: Iterable[Grant]) -> None:
        self._grants = tuple(grants)

    def levels(self, operator_id: str, system_digest: str, now: int) -> frozenset[Level]:
        held = {
            g.level
            for g in self._grants
            if g.operator_id == operator_id and g.system_digest == system_digest and g.active(now)
        }
        effective: set[Level] = set()
        if Level.L1 in held:
            effective |= {Level.L0, Level.L1}
        elif Level.L0 in held:
            effective.add(Level.L0)
        # Independent grants count only together with L1 on the same system.
        if Level.L1 in held:
            effective |= held & {Level.L2, Level.L3}
        return frozenset(effective)

    def has(self, operator_id: str, system_digest: str, level: Level, now: int) -> bool:
        return level in self.levels(operator_id, system_digest, now)

    def systems(self, operator_id: str, now: int) -> tuple[str, ...]:
        return tuple(sorted({g.system_digest for g in self._grants if g.operator_id == operator_id and g.active(now)}))
