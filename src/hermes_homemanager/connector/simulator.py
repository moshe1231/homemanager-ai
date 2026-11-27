"""In-memory Home Manager simulator (BL-109, TESTING §4).

Reproduces the *observable contract* of the platform, never its HTML or internals:

* a write replaces the whole action list of one key event; an empty list removes it;
* actions must reference existing devices with an allowed action code;
* sessions can expire; logins can fail; device authorization can be required;
* faults can be injected: transient errors, "written but the response was lost", a
  concurrent external change between read and write, an interface version change;
* a **physical-effects counter** is incremented by anything that would actuate equipment.
  The simulator exposes such an entry point (``_actuate``) only so tests can prove that no
  product code path ever reaches it; programming tests assert the counter stays at zero.

The simulator keeps a ``highest_fencing_token`` per system and rejects stale tokens, which
models the broker-side check. It does **not** model a third party writing directly on the
platform with no token at all: ``inject_external_change`` does exactly that, and only the
precondition and the final diff can catch it (ADR-0010 limitation).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from hermes_homemanager.connector.port import CONNECTOR_CONTRACT_VERSION, TargetRef, WriteResult
from hermes_homemanager.domain.snapshot import SystemSnapshot
from hermes_homemanager.domain.system import ActionList, KeyEvent, SystemIdentity, SystemInventory
from hermes_homemanager.errors import ErrorCode, HhmError

__all__ = ["Fault", "PhysicalEffects", "SimulatedSystem", "Simulator"]


@dataclass
class PhysicalEffects:
    """Counts would-be physical actuations. Must stay 0 in every programming test."""

    count: int = 0
    log: list[str] = field(default_factory=list)

    def record(self, what: str) -> None:
        self.count += 1
        self.log.append(what)


@dataclass
class Fault:
    """One-shot fault triggered on the Nth matching call (1-based)."""

    method: str
    on_call: int
    kind: str  # "transient" | "lost_response" | "external_change" | "session_expired" | "interface_changed"
    external_actions: ActionList | None = None


@dataclass
class SimulatedSystem:
    identity: SystemIdentity
    inventory: SystemInventory
    state: dict[str, ActionList]
    session_valid: bool = True
    highest_fencing_token: int = 0


class Simulator:
    contract_version = CONNECTOR_CONTRACT_VERSION

    def __init__(self, clock: Callable[[], int]) -> None:
        self._clock = clock
        self._systems: dict[str, SimulatedSystem] = {}
        self._faults: list[Fault] = []
        self._calls: dict[str, int] = {}
        self.physical_effects = PhysicalEffects()
        self.writes: list[str] = []

    # ---- setup -------------------------------------------------------------------------
    def add_system(self, inventory: SystemInventory, state: dict[KeyEvent, ActionList] | None = None) -> None:
        code = inventory.system.system_code
        if code in self._systems:
            raise ValueError(f"system {code} already exists")
        initial: dict[str, ActionList] = {k.key: ActionList() for k in inventory.key_events()}
        for k, v in (state or {}).items():
            if k.key not in initial:
                raise ValueError(f"key event {k.key} does not exist in the inventory")
            self._validate_actions(inventory, v)
            initial[k.key] = v
        self._systems[code] = SimulatedSystem(identity=inventory.system, inventory=inventory, state=initial)

    def inject(self, fault: Fault) -> None:
        self._faults.append(fault)

    def expire_session(self, system_code: str) -> None:
        self._sys(TargetRef(system_code=system_code)).session_valid = False

    def renew_session(self, system_code: str) -> None:
        self._sys(TargetRef(system_code=system_code)).session_valid = True

    def inject_external_change(self, system_code: str, key_event: KeyEvent, actions: ActionList) -> None:
        """A third party changes the platform directly (no broker, no fencing token)."""
        s = self._sys(TargetRef(system_code=system_code))
        if key_event.key not in s.state:
            raise HhmError(ErrorCode.NOT_FOUND, "key event not found")
        # Validate the entire replacement before publishing any state change.
        self._validate_actions(s.inventory, actions)
        s.state[key_event.key] = actions

    # ---- internals ---------------------------------------------------------------------
    def _sys(self, target: TargetRef) -> SimulatedSystem:
        s = self._systems.get(target.system_code)
        if s is None:
            raise HhmError(ErrorCode.NOT_FOUND, "system not found")
        return s

    def _tick(self, method: str, target: TargetRef, key_event: KeyEvent | None = None) -> Fault | None:
        """Consume this call's faults, then enforce the session, in a fixed precedence (N01).

        1. Matching one-shot faults are consumed in order: ``transient``/``interface_changed``
           raise; ``session_expired`` invalidates the session; ``external_change`` is applied
           with the regular validation; ``lost_response`` is only armed, never returned early.
        2. An invalid session raises ``SESSION_EXPIRED``; an armed ``lost_response`` is discarded
           because no write was authorized, so it cannot fake a completed mutation later.
        3. The caller then checks existence, fencing, precondition and actions, mutates state,
           history and fencing together, and only afterwards applies an armed ``lost_response``.
        """
        n = self._calls.get(method, 0) + 1
        self._calls[method] = n
        s = self._sys(target)
        armed: Fault | None = None
        for f in list(self._faults):
            if f.method == method and f.on_call == n:
                self._faults.remove(f)
                if f.kind == "transient":
                    raise HhmError(ErrorCode.TRANSIENT, "simulated transient error", retryable=True)
                if f.kind == "session_expired":
                    s.session_valid = False
                elif f.kind == "interface_changed":
                    raise HhmError(ErrorCode.INTERFACE_CHANGED, "simulated interface change")
                elif f.kind == "external_change":
                    if key_event is None:
                        raise HhmError(ErrorCode.INVALID_REQUEST, "external change requires a key event")
                    self.inject_external_change(target.system_code, key_event, f.external_actions or ActionList())
                elif f.kind == "lost_response":
                    armed = f
                else:
                    raise HhmError(ErrorCode.INVALID_REQUEST, "unknown simulated fault")
        if not s.session_valid:
            raise HhmError(ErrorCode.SESSION_EXPIRED, "session expired", retryable=True)
        return armed

    @staticmethod
    def _validate_actions(inventory: SystemInventory, actions: ActionList) -> None:
        for a in actions.actions:
            dev = inventory.device(a.device_id)
            if dev is None:
                raise HhmError(ErrorCode.INVALID_REQUEST, "action references an unknown device")
            if a.action_code not in dev.allowed_actions:
                raise HhmError(ErrorCode.INVALID_REQUEST, "action code not allowed for this device")
            if a.environment_id != dev.environment_id:
                raise HhmError(ErrorCode.INVALID_REQUEST, "action environment does not match the device")

    def _actuate(self, what: str) -> None:
        """Would-be physical actuation. No product code may call this (asserted by tests)."""
        self.physical_effects.record(what)

    # ---- ConnectorPort -------------------------------------------------------------------
    def identify(self, target: TargetRef) -> SystemIdentity:
        self._tick("identify", target)
        return self._sys(target).identity

    def inventory(self, target: TargetRef) -> SystemInventory:
        self._tick("inventory", target)
        return self._sys(target).inventory

    def read_key_event(self, target: TargetRef, key_event: KeyEvent) -> ActionList:
        self._tick("read_key_event", target, key_event)
        s = self._sys(target)
        if key_event.key not in s.state:
            raise HhmError(ErrorCode.NOT_FOUND, "key event not found")
        return s.state[key_event.key]

    def snapshot(self, target: TargetRef) -> SystemSnapshot:
        self._tick("snapshot", target)
        s = self._sys(target)
        by_key = {k.key: k for k in s.inventory.key_events()}
        return SystemSnapshot.build(s.identity, self._clock(), {by_key[k]: v for k, v in s.state.items()})

    def write_key_event(
        self,
        target: TargetRef,
        key_event: KeyEvent,
        actions: ActionList,
        *,
        expected_before_digest: str,
        fencing_token: int,
    ) -> WriteResult:
        fault = self._tick("write_key_event", target, key_event)
        s = self._sys(target)
        if key_event.key not in s.state:
            raise HhmError(ErrorCode.NOT_FOUND, "key event not found")
        if fencing_token < s.highest_fencing_token:
            raise HhmError(ErrorCode.STALE_FENCING_TOKEN, "stale fencing token")
        current = s.state[key_event.key]
        if current.digest != expected_before_digest:
            raise HhmError(ErrorCode.PRECONDITION_FAILED, "current state differs from the expected state")
        self._validate_actions(s.inventory, actions)
        s.highest_fencing_token = max(s.highest_fencing_token, fencing_token)
        s.state[key_event.key] = actions
        self.writes.append(key_event.key)
        if fault is not None and fault.kind == "lost_response":
            raise HhmError(ErrorCode.TRANSIENT, "response lost after write", retryable=True)
        return WriteResult(key=key_event.key, before_digest=current.digest, after_digest=actions.digest)
