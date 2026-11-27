"""SP01-R2 / N01: session validity takes precedence over injected response faults.

Precedence of one ``write_key_event`` call in the simulator (documented contract):

1. matching one-shot faults are consumed, in order; ``transient`` and ``interface_changed``
   raise immediately; ``session_expired`` invalidates the session; ``external_change`` is applied
   with the regular validation; ``lost_response`` is only *armed*;
2. session validity: an expired session raises ``SESSION_EXPIRED`` and nothing else happens —
   an armed ``lost_response`` is discarded because no write was authorized to happen;
3. key-event existence, fencing token, precondition digest, action validation;
4. mutation (state, write history, fencing) as one step;
5. only after a completed mutation can an armed ``lost_response`` hide the response.
"""

from __future__ import annotations

import pytest

from hermes_homemanager.connector import Fault, Simulator, TargetRef
from hermes_homemanager.domain import Action, ActionList, KeyEvent, SystemInventory
from hermes_homemanager.errors import ErrorCode, HhmError


def _changed(inv: SystemInventory, current: ActionList) -> ActionList:
    if not current.is_empty:
        return ActionList()
    device = inv.devices[0]
    return ActionList(
        actions=(
            Action(
                device_id=device.device_id, action_code=device.allowed_actions[0], environment_id=device.environment_id
            ),
        )
    )


def _setup(sim: Simulator, target: TargetRef) -> tuple[KeyEvent, ActionList, ActionList]:
    inv = sim.inventory(target)
    key = inv.key_events()[0]
    current = sim.read_key_event(target, key)
    return key, current, _changed(inv, current)


def _fencing(sim: Simulator, target: TargetRef) -> int:
    return sim._sys(target).highest_fencing_token


@pytest.mark.security
@pytest.mark.parametrize("expiry", ["before_call", "fault_in_same_call"])
def test_expired_session_wins_over_lost_response(sim: Simulator, target: TargetRef, expiry: str) -> None:
    key, current, new = _setup(sim, target)
    before = sim.snapshot(target)
    fencing_before = _fencing(sim, target)
    if expiry == "before_call":
        sim.expire_session(target.system_code)
    else:
        sim.inject(Fault(method="write_key_event", on_call=1, kind="session_expired"))
    sim.inject(Fault(method="write_key_event", on_call=1, kind="lost_response"))
    with pytest.raises(HhmError) as error:
        sim.write_key_event(target, key, new, expected_before_digest=current.digest, fencing_token=5)
    assert error.value.code is ErrorCode.SESSION_EXPIRED
    assert sim.writes == []
    assert _fencing(sim, target) == fencing_before
    assert sim.physical_effects.count == 0
    sim.renew_session(target.system_code)
    assert sim.snapshot(target).states == before.states
    # The discarded lost_response must not resurface on the next, now authorized, write.
    result = sim.write_key_event(target, key, new, expected_before_digest=current.digest, fencing_token=5)
    assert result.after_digest == new.digest
    assert sim.writes == [key.key]


@pytest.mark.security
def test_valid_session_write_then_lost_response_is_preserved(sim: Simulator, target: TargetRef) -> None:
    key, current, new = _setup(sim, target)
    sim.inject(Fault(method="write_key_event", on_call=1, kind="lost_response"))
    with pytest.raises(HhmError) as error:
        sim.write_key_event(target, key, new, expected_before_digest=current.digest, fencing_token=3)
    assert error.value.code is ErrorCode.TRANSIENT and error.value.retryable
    assert sim.writes == [key.key]
    assert _fencing(sim, target) == 3
    assert sim.read_key_event(target, key) == new
    assert sim.physical_effects.count == 0


@pytest.mark.security
@pytest.mark.parametrize(
    ("problem", "code"),
    [
        ("precondition", ErrorCode.PRECONDITION_FAILED),
        ("stale_token", ErrorCode.STALE_FENCING_TOKEN),
        ("invalid_action", ErrorCode.INVALID_REQUEST),
    ],
)
def test_rejected_write_with_lost_response_reports_rejection_and_changes_nothing(
    sim: Simulator, target: TargetRef, problem: str, code: ErrorCode
) -> None:
    key, current, new = _setup(sim, target)
    if problem == "stale_token":
        sim.write_key_event(target, key, current, expected_before_digest=current.digest, fencing_token=7)
        sim.writes.clear()
    before = sim.snapshot(target)
    fencing_before = _fencing(sim, target)
    digest = "0" * 64 if problem == "precondition" else current.digest
    actions = new
    if problem == "invalid_action":
        device = sim.inventory(target).devices[0]
        actions = ActionList(
            actions=(Action(device_id=device.device_id, action_code="UNKNOWN", environment_id=device.environment_id),)
        )
    token = 1 if problem == "stale_token" else 8
    sim.inject(Fault(method="write_key_event", on_call=sim._calls.get("write_key_event", 0) + 1, kind="lost_response"))
    with pytest.raises(HhmError) as error:
        sim.write_key_event(target, key, actions, expected_before_digest=digest, fencing_token=token)
    assert error.value.code is code
    assert sim.writes == []
    assert _fencing(sim, target) == fencing_before
    assert sim.snapshot(target).states == before.states


@pytest.mark.security
@pytest.mark.parametrize("method", ["read_key_event", "snapshot", "identify", "inventory"])
def test_expired_session_on_reads_is_not_masked_by_lost_response(
    sim: Simulator, target: TargetRef, method: str
) -> None:
    key, _, _ = _setup(sim, target)
    sim.expire_session(target.system_code)
    sim.inject(Fault(method=method, on_call=sim._calls.get(method, 0) + 1, kind="lost_response"))
    call = (lambda: sim.read_key_event(target, key)) if method == "read_key_event" else getattr(sim, method)
    args = () if method == "read_key_event" else (target,)
    with pytest.raises(HhmError) as error:
        call(*args)
    assert error.value.code is ErrorCode.SESSION_EXPIRED
    assert sim.writes == []


def test_unknown_fault_kind_fails_closed_without_effects(sim: Simulator, target: TargetRef) -> None:
    key, current, new = _setup(sim, target)
    before = sim.snapshot(target)
    sim.inject(Fault(method="write_key_event", on_call=1, kind="unsupported-synthetic-kind"))
    with pytest.raises(HhmError) as error:
        sim.write_key_event(target, key, new, expected_before_digest=current.digest, fencing_token=2)
    assert error.value.code is ErrorCode.INVALID_REQUEST
    assert sim.writes == [] and _fencing(sim, target) == 0
    assert sim.snapshot(target).states == before.states
