"""In-memory reference Lock Manager (BL-111; persistent implementation is SP02/BL-208).

Implements the :class:`~hermes_homemanager.domain.execution.LockManager` contract so the
conceptual lease tests ported from the pilot skill run against the product's interface.
Each method is atomic across threads sharing this instance. It is **not** safe across
processes and must not be used by the broker; a successful check does not reserve a write.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from threading import Lock

from hermes_homemanager.domain.execution import Lease
from hermes_homemanager.errors import ErrorCode, HhmError

__all__ = ["InMemoryLockManager"]


@dataclass
class InMemoryLockManager:
    _leases: dict[str, Lease] = field(default_factory=dict)
    _highest: dict[str, int] = field(default_factory=dict)
    _mutex: Lock = field(default_factory=Lock, init=False, repr=False, compare=False)

    def acquire(self, system_digest: str, owner: str, ttl_s: int, now: int) -> Lease | None:
        if ttl_s <= 0:
            raise ValueError("ttl_s must be positive")
        with self._mutex:
            current = self._leases.get(system_digest)
            if current is not None and current.expires_at > now and current.owner != owner:
                return None  # busy: another live owner
            fencing_token = self._highest.get(system_digest, 0) + 1
            lease = Lease(system_digest=system_digest, owner=owner, fencing_token=fencing_token, expires_at=now + ttl_s)
            self._highest[system_digest] = fencing_token
            self._leases[system_digest] = lease
            return lease

    def check(self, lease: Lease, now: int) -> None:
        with self._mutex:
            if lease.fencing_token < self._highest.get(lease.system_digest, 0):
                raise HhmError(ErrorCode.STALE_FENCING_TOKEN, "a newer lease exists for this system")
            if self._leases.get(lease.system_digest) != lease:
                raise HhmError(ErrorCode.LOCKED, "lease does not match the active lease")
            if now >= lease.expires_at:
                raise HhmError(ErrorCode.LOCKED, "lease expired")

    def release(self, lease: Lease) -> None:
        with self._mutex:
            if self._leases.get(lease.system_digest) != lease:
                raise HhmError(ErrorCode.LOCKED, "only the exact active lease can be released")
            del self._leases[lease.system_digest]
