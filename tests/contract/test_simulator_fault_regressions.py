"""SP01-R06: rejected synthetic changes leave a valid, unchanged simulator snapshot."""

import pytest

from hermes_homemanager.connector import Fault, Simulator, TargetRef
from hermes_homemanager.domain import Action, ActionList, KeyEvent, KeyEventKind, SystemInventory
from hermes_homemanager.errors import ErrorCode, HhmError


def _apply_change(sim: Simulator, target: TargetRef, key: KeyEvent, path: str, digest: str) -> None:
    if path == "direct":
        sim.inject_external_change(target.system_code, key, ActionList())
    elif path == "read_key_event":
        sim.read_key_event(target, key)
    else:
        sim.write_key_event(target, key, ActionList(), expected_before_digest=digest, fencing_token=99)


@pytest.mark.parametrize("path", ["direct", "read_key_event", "write_key_event"])
@pytest.mark.parametrize("event_problem", ["module", "input", "disabled"])
def test_external_change_rejects_nonexistent_events_without_corrupting_snapshot(
    sim: Simulator, target: TargetRef, path: str, event_problem: str
) -> None:
    before = sim.snapshot(target)
    inventory = sim.inventory(target)
    if event_problem == "module":
        key = KeyEvent(module_id="mod-unknown", input_index=1, event=KeyEventKind.CLICK)
    elif event_problem == "input":
        key = KeyEvent(module_id=inventory.modules[0].module_id, input_index=64, event=KeyEventKind.CLICK)
    else:
        disabled = next((m, i) for m in inventory.modules for i in m.inputs if i.input_type.value == "disabled")
        key = KeyEvent(module_id=disabled[0].module_id, input_index=disabled[1].index, event=KeyEventKind.CLICK)
    if path != "direct":
        sim.inject(Fault(method=path, on_call=1, kind="external_change", external_actions=ActionList()))
    with pytest.raises(HhmError) as error:
        _apply_change(sim, target, key, path, "0" * 64)
    assert error.value.code is ErrorCode.NOT_FOUND
    assert sim.snapshot(target) == before
    assert not sim.writes
    assert sim.physical_effects.count == 0


@pytest.mark.parametrize("method", ["read_key_event", "write_key_event"])
@pytest.mark.parametrize("invalid_field", ["device_id", "action_code", "environment_id"])
def test_fault_action_incompatible_with_inventory_is_rejected_atomically(
    sim: Simulator, target: TargetRef, method: str, invalid_field: str
) -> None:
    inventory = sim.inventory(target)
    before = sim.snapshot(target)
    key = inventory.key_events()[0]
    current = before.get(key)
    assert current is not None
    device = inventory.devices[0]
    good = Action(
        device_id=device.device_id, action_code=device.allowed_actions[0], environment_id=device.environment_id
    )
    bad = good.model_copy(update={invalid_field: "UNKNOWN"})
    actions = ActionList(actions=(good, bad))
    sim.inject(Fault(method=method, on_call=1, kind="external_change", external_actions=actions))
    with pytest.raises(HhmError) as error:
        _apply_change(sim, target, key, method, current.digest)
    assert error.value.code is ErrorCode.INVALID_REQUEST
    assert sim.snapshot(target) == before
    assert not sim.writes
    assert sim.physical_effects.count == 0
    # Rejected one-shot injection is consumed and must not advance the broker's fencing state.
    sim.write_key_event(target, key, ActionList(), expected_before_digest=current.digest, fencing_token=1)
    assert sim.read_key_event(target, key).is_empty


@pytest.mark.parametrize("method", ["identify", "inventory", "snapshot"])
def test_external_change_requires_a_key_event_at_application(sim: Simulator, target: TargetRef, method: str) -> None:
    before = sim.snapshot(target)
    on_call = 2 if method == "snapshot" else 1
    sim.inject(Fault(method=method, on_call=on_call, kind="external_change", external_actions=ActionList()))
    with pytest.raises(HhmError) as error:
        getattr(sim, method)(target)
    assert error.value.code is ErrorCode.INVALID_REQUEST
    assert sim.snapshot(target) == before


def test_valid_fault_uses_inventory_in_force_at_application(sim: Simulator, target: TargetRef) -> None:
    """The application path must accept compatible changes, not reject every injection."""
    inventory: SystemInventory = sim.inventory(target)
    key = inventory.key_events()[0]
    device = inventory.devices[0]
    changed = ActionList(
        actions=(
            Action(
                device_id=device.device_id, action_code=device.allowed_actions[0], environment_id=device.environment_id
            ),
        )
    )
    sim.inject(Fault(method="read_key_event", on_call=1, kind="external_change", external_actions=changed))
    assert sim.read_key_event(target, key) == changed
    assert sim.snapshot(target).get(key) == changed
    assert not sim.writes  # direct platform change is not a broker write
    assert sim.physical_effects.count == 0
