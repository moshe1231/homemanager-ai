"""ConnectorPort contract (BL-109). The same suite will run against the web adapter in SP03.

Every adapter fixture must satisfy these tests. Today only the simulator exists.
"""

from __future__ import annotations

import pytest

from hermes_homemanager.connector import ConnectorPort, Fault, Simulator, TargetRef
from hermes_homemanager.domain import Action, ActionList, KeyEvent, KeyEventKind, SystemInventory
from hermes_homemanager.errors import ErrorCode, HhmError

ADAPTERS = ["simulator"]


@pytest.fixture(params=ADAPTERS)
def adapter(request: pytest.FixtureRequest, sim: Simulator) -> ConnectorPort:
    if request.param == "simulator":
        return sim
    raise AssertionError(request.param)  # pragma: no cover


def _some_new_list(inv: SystemInventory, current: ActionList) -> ActionList:
    for d in inv.devices:
        for code in d.allowed_actions:
            cand = ActionList(
                actions=(Action(device_id=d.device_id, action_code=code, environment_id=d.environment_id),)
            )
            if cand != current:
                return cand
    raise AssertionError("no alternative action")  # pragma: no cover


def test_contract_is_runtime_checkable(adapter: ConnectorPort) -> None:
    assert isinstance(adapter, ConnectorPort)
    assert adapter.contract_version == 1


def test_identify_and_inventory(adapter: ConnectorPort, target: TargetRef, system_a: tuple) -> None:  # type: ignore[type-arg]
    inv, _ = system_a
    assert adapter.identify(target) == inv.system
    assert adapter.inventory(target) == inv


def test_unknown_system_is_not_found(adapter: ConnectorPort) -> None:
    with pytest.raises(HhmError) as e:
        adapter.identify(TargetRef(system_code="SYS-DEMO-Z"))
    assert e.value.code is ErrorCode.NOT_FOUND


def test_snapshot_covers_every_enabled_key_event(adapter: ConnectorPort, target: TargetRef, system_a: tuple) -> None:  # type: ignore[type-arg]
    inv, state = system_a
    snap = adapter.snapshot(target)
    assert {s.key_event.key for s in snap.states} == {k.key for k in inv.key_events()}
    for k, v in state.items():
        assert snap.get(k) == v


def test_write_replaces_the_whole_list_and_touches_nothing_else(
    adapter: ConnectorPort,
    target: TargetRef,
    system_a: tuple,  # type: ignore[type-arg]
) -> None:
    inv, _ = system_a
    before = adapter.snapshot(target)
    ke = inv.key_events()[0]
    cur = adapter.read_key_event(target, ke)
    new = _some_new_list(inv, cur)
    res = adapter.write_key_event(target, ke, new, expected_before_digest=cur.digest, fencing_token=1)
    assert (res.before_digest, res.after_digest) == (cur.digest, new.digest)
    assert adapter.read_key_event(target, ke) == new
    after = adapter.snapshot(target)
    changed = {s.key_event.key for s in after.states} - set()
    diff = [k for k in changed if before.as_mapping()[k] != after.as_mapping()[k]]
    assert diff == [ke.key]


def test_empty_list_removes(adapter: ConnectorPort, target: TargetRef, system_a: tuple) -> None:  # type: ignore[type-arg]
    _, state = system_a
    ke = next(iter(state))
    cur = adapter.read_key_event(target, ke)
    adapter.write_key_event(target, ke, ActionList(), expected_before_digest=cur.digest, fencing_token=1)
    assert adapter.read_key_event(target, ke).is_empty


@pytest.mark.security
def test_precondition_mismatch_never_overwrites(adapter: ConnectorPort, target: TargetRef, system_a: tuple) -> None:  # type: ignore[type-arg]
    inv, _ = system_a
    ke = inv.key_events()[0]
    cur = adapter.read_key_event(target, ke)
    with pytest.raises(HhmError) as e:
        adapter.write_key_event(target, ke, _some_new_list(inv, cur), expected_before_digest="0" * 64, fencing_token=1)
    assert e.value.code is ErrorCode.PRECONDITION_FAILED
    assert adapter.read_key_event(target, ke) == cur


@pytest.mark.security
def test_stale_fencing_token_is_rejected(adapter: ConnectorPort, target: TargetRef, system_a: tuple) -> None:  # type: ignore[type-arg]
    inv, _ = system_a
    k1, k2 = inv.key_events()[:2]
    c1 = adapter.read_key_event(target, k1)
    adapter.write_key_event(target, k1, _some_new_list(inv, c1), expected_before_digest=c1.digest, fencing_token=5)
    c2 = adapter.read_key_event(target, k2)
    with pytest.raises(HhmError) as e:
        adapter.write_key_event(target, k2, _some_new_list(inv, c2), expected_before_digest=c2.digest, fencing_token=4)
    assert e.value.code is ErrorCode.STALE_FENCING_TOKEN
    assert adapter.read_key_event(target, k2) == c2


@pytest.mark.parametrize(
    ("mutate", "code"),
    [
        (lambda a: a.model_copy(update={"device_id": "dev-unknown"}), ErrorCode.INVALID_REQUEST),
        (lambda a: a.model_copy(update={"action_code": "SELF_DESTRUCT"}), ErrorCode.INVALID_REQUEST),
        (lambda a: a.model_copy(update={"environment_id": "env-99"}), ErrorCode.INVALID_REQUEST),
    ],
)
def test_invalid_actions_are_rejected(adapter: ConnectorPort, target: TargetRef, system_a: tuple, mutate, code) -> None:  # type: ignore[type-arg,no-untyped-def]
    inv, _ = system_a
    ke = inv.key_events()[0]
    cur = adapter.read_key_event(target, ke)
    good = _some_new_list(inv, cur).actions[0]
    with pytest.raises(HhmError) as e:
        adapter.write_key_event(
            target, ke, ActionList(actions=(mutate(good),)), expected_before_digest=cur.digest, fencing_token=1
        )
    assert e.value.code is code
    assert adapter.read_key_event(target, ke) == cur


def test_unknown_key_event(adapter: ConnectorPort, target: TargetRef) -> None:
    ke = KeyEvent(module_id="mod-a99", input_index=1, event=KeyEventKind.CLICK)
    with pytest.raises(HhmError) as e:
        adapter.read_key_event(target, ke)
    assert e.value.code is ErrorCode.NOT_FOUND
    with pytest.raises(HhmError):
        adapter.write_key_event(target, ke, ActionList(), expected_before_digest="0" * 64, fencing_token=1)


# ---- simulator-specific fault injection (models what the web adapter must survive) ----
def test_session_expiry_and_renewal(sim: Simulator, target: TargetRef) -> None:
    sim.expire_session(target.system_code)
    with pytest.raises(HhmError) as e:
        sim.snapshot(target)
    assert e.value.code is ErrorCode.SESSION_EXPIRED and e.value.retryable
    sim.renew_session(target.system_code)
    sim.snapshot(target)


def test_injected_faults(sim: Simulator, target: TargetRef, system_a: tuple) -> None:  # type: ignore[type-arg]
    sim.inject(Fault(method="snapshot", on_call=1, kind="transient"))
    with pytest.raises(HhmError) as e:
        sim.snapshot(target)
    assert e.value.code is ErrorCode.TRANSIENT
    sim.snapshot(target)  # one-shot
    sim.inject(Fault(method="inventory", on_call=1, kind="interface_changed"))
    with pytest.raises(HhmError) as e:
        sim.inventory(target)
    assert e.value.code is ErrorCode.INTERFACE_CHANGED
    sim.inject(Fault(method="identify", on_call=1, kind="session_expired"))
    with pytest.raises(HhmError) as e:
        sim.identify(target)
    assert e.value.code is ErrorCode.SESSION_EXPIRED


@pytest.mark.security
def test_lost_response_after_write_is_visible_on_reread(sim: Simulator, target: TargetRef, system_a: tuple) -> None:  # type: ignore[type-arg]
    """REC: 'written but the response was lost' — only a re-read tells the truth (SECURITY §13.8)."""
    inv, _ = system_a
    ke = inv.key_events()[0]
    cur = sim.read_key_event(target, ke)
    new = _some_new_list(inv, cur)
    sim.inject(Fault(method="write_key_event", on_call=1, kind="lost_response"))
    with pytest.raises(HhmError) as e:
        sim.write_key_event(target, ke, new, expected_before_digest=cur.digest, fencing_token=1)
    assert e.value.retryable
    assert sim.read_key_event(target, ke) == new


@pytest.mark.security
def test_external_change_between_read_and_write_is_caught_by_precondition(
    sim: Simulator,
    target: TargetRef,
    system_a: tuple,  # type: ignore[type-arg]
) -> None:
    """CON-03: a third party changes the platform directly (no fencing token involved)."""
    inv, _ = system_a
    ke = inv.key_events()[0]
    cur = sim.read_key_event(target, ke)
    external = _some_new_list(inv, cur)
    sim.inject(Fault(method="write_key_event", on_call=1, kind="external_change", external_actions=external))
    with pytest.raises(HhmError) as e:
        sim.write_key_event(
            target, ke, _some_new_list(inv, external), expected_before_digest=cur.digest, fencing_token=1
        )
    assert e.value.code is ErrorCode.PRECONDITION_FAILED
    assert sim.read_key_event(target, ke) == external  # never overwritten


def test_external_change_without_token_is_not_stopped_by_fencing(
    sim: Simulator, target: TargetRef, system_a: tuple
) -> None:  # type: ignore[type-arg]
    """Documents the ADR-0010 limitation: fencing does not control direct platform changes."""
    inv, _ = system_a
    ke = inv.key_events()[0]
    cur = sim.read_key_event(target, ke)
    sim.write_key_event(target, ke, _some_new_list(inv, cur), expected_before_digest=cur.digest, fencing_token=10)
    sim.inject_external_change(target.system_code, ke, ActionList())
    assert sim.read_key_event(target, ke).is_empty


def test_simulator_setup_validation(clock, system_a: tuple) -> None:  # type: ignore[no-untyped-def,type-arg]
    inv, state = system_a
    s = Simulator(clock)
    s.add_system(inv, state)
    with pytest.raises(ValueError, match="already exists"):
        s.add_system(inv)
    s2 = Simulator(clock)
    with pytest.raises(ValueError, match="does not exist"):
        s2.add_system(inv, {KeyEvent(module_id="mod-a99", input_index=1, event=KeyEventKind.CLICK): ActionList()})
