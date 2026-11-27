"""System and inventory model validation; simulator invariants; fixture determinism (BL-109, BL-110)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from hermes_homemanager.connector import Simulator, TargetRef
from hermes_homemanager.domain import (
    Action,
    ActionList,
    Device,
    DeviceType,
    Environment,
    InputType,
    KeyEvent,
    KeyEventKind,
    Level,
    Module,
    ModuleInput,
    SystemInventory,
)
from hermes_homemanager.domain.system import MAX_ACTIONS_PER_EVENT
from hermes_homemanager.fixtures import ACTIONS_BY_TYPE, generate_system, synthetic_identity
from hermes_homemanager.policy import Grant, GrantSet

ROOT = Path(__file__).resolve().parents[2]


def test_key_event_complement_and_bounds() -> None:
    k = KeyEvent(module_id="mod-a01", input_index=3, event=KeyEventKind.CLICK)
    assert k.complement().event is KeyEventKind.HOLD
    assert k.complement().complement() == k
    for bad in (0, 65):
        with pytest.raises(ValidationError):
            KeyEvent(module_id="m", input_index=bad, event=KeyEventKind.CLICK)
        with pytest.raises(ValidationError):
            ModuleInput(index=bad, input_type=InputType.PUSHBUTTON)


def test_action_list_bound() -> None:
    a = Action(device_id="d", action_code="ON", environment_id="e")
    ActionList(actions=(a,) * MAX_ACTIONS_PER_EVENT)
    with pytest.raises(ValidationError, match="at most"):
        ActionList(actions=(a,) * (MAX_ACTIONS_PER_EVENT + 1))


def test_device_and_module_validation() -> None:
    with pytest.raises(ValidationError, match="unique"):
        Device(device_id="d", name="n", type=DeviceType.RELAY, environment_id="e", allowed_actions=("ON", "ON"))
    ins = (ModuleInput(index=1, input_type=InputType.PUSHBUTTON),)
    with pytest.raises(ValidationError, match="duplicate input"):
        Module(module_id="m", family="f", name="n", inputs=ins * 2)
    with pytest.raises(ValidationError, match="outputs"):
        Module(module_id="m", family="f", name="n", inputs=ins, outputs=65)


@pytest.mark.parametrize(
    "bad",
    ["has space", "", "x" * 129, "-leading", "ação", "a/b", "a\nb"],
)
def test_identifiers_are_strict(bad: str) -> None:
    with pytest.raises(ValidationError):
        Environment(environment_id=bad, name="x")


def test_inventory_referential_integrity() -> None:
    inv, _ = generate_system(5)
    e = inv.environments[0]
    with pytest.raises(ValidationError, match="duplicate environment"):
        SystemInventory(system=inv.system, environments=(e, e), modules=(), devices=())
    m = inv.modules[0]
    with pytest.raises(ValidationError, match="duplicate module"):
        SystemInventory(system=inv.system, environments=inv.environments, modules=(m, m), devices=())
    d = inv.devices[0]
    with pytest.raises(ValidationError, match="duplicate device"):
        SystemInventory(system=inv.system, environments=inv.environments, modules=(), devices=(d, d))
    orphan = d.model_copy(update={"environment_id": "env-zz"})
    with pytest.raises(ValidationError, match="unknown environment"):
        SystemInventory(system=inv.system, environments=inv.environments, modules=(), devices=(orphan,))
    assert inv.device("nope") is None
    assert inv.has_input(m.module_id, 1) and not inv.has_input(m.module_id, 64)


def test_disabled_inputs_have_no_key_events() -> None:
    inv, _ = generate_system(5, inputs_per_module=4)
    disabled = [(m.module_id, i.index) for m in inv.modules for i in m.inputs if i.input_type is InputType.DISABLED]
    assert disabled
    keys = {(k.module_id, k.input_index) for k in inv.key_events()}
    assert not set(disabled) & keys


# ---- fixtures ---------------------------------------------------------------------------
def test_generator_is_deterministic_and_synthetic() -> None:
    a1, s1 = generate_system(101, letter="A")
    a2, s2 = generate_system(101, letter="A")
    assert a1 == a2 and s1 == s2
    assert generate_system(102, letter="A") != (a1, s1)
    assert a1.system.system_code.startswith("SYS-DEMO-")
    assert a1.system.origin.endswith(".example.invalid:9443")
    for d in a1.devices:
        assert set(d.allowed_actions) <= set(ACTIONS_BY_TYPE[d.type])


@pytest.mark.parametrize(("name", "seed", "letter"), [("system-a.json", 101, "A"), ("system-b.json", 202, "B")])
def test_versioned_fixture_files_match_the_generator(name: str, seed: int, letter: str) -> None:
    import importlib.util

    spec = importlib.util.spec_from_file_location("export_fixtures", ROOT / "scripts" / "export_fixtures.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    on_disk = (ROOT / "fixtures" / "synthetic" / "systems" / name).read_text(encoding="utf-8")
    assert on_disk == mod.render(seed, letter), "run scripts/export_fixtures.py"
    doc = json.loads(on_disk)
    SystemInventory.model_validate(doc["inventory"])


def test_topology_fixtures_contain_the_documented_intentional_errors() -> None:
    readme = (ROOT / "fixtures" / "synthetic" / "README.md").read_text(encoding="utf-8")
    a = (ROOT / "fixtures" / "synthetic" / "topologies" / "system-a-topology.csv").read_text(encoding="utf-8")
    b = (ROOT / "fixtures" / "synthetic" / "topologies" / "system-b-topology.csv").read_text(encoding="utf-8")
    for err in ("E1", "E2", "E3", "E4", "E5", "E6"):
        assert err in a and f"| {err} |" in readme
    assert "E7" in b and "| E7 |" in readme
    cust = json.loads((ROOT / "fixtures" / "synthetic" / "customizations" / "system-a-keypads.json").read_text())
    models = {k["model"] for k in cust["keypads"]}
    assert models == {"4-keys", "6-keys"}
    assert any(k["physical_order"] != sorted(k["physical_order"]) for k in cust["keypads"])


# ---- grants edge cases ----------------------------------------------------------------
def test_grantset_systems_and_has() -> None:
    g = GrantSet(
        [
            Grant(operator_id="op-a", system_digest="2" * 64, level=Level.L1),
            Grant(operator_id="op-a", system_digest="1" * 64, level=Level.L0),
            Grant(operator_id="op-a", system_digest="3" * 64, level=Level.L1, revoked=True),
            Grant(operator_id="op-b", system_digest="9" * 64, level=Level.L1),
        ]
    )
    assert g.systems("op-a", 0) == ("1" * 64, "2" * 64)
    assert g.has("op-a", "2" * 64, Level.L0, 0)
    assert not g.has("op-a", "1" * 64, Level.L1, 0)


# ---- simulator: no actuation path ------------------------------------------------------
def test_phy02_simulator_has_no_public_actuation_method(sim: Simulator) -> None:
    forbidden = {"command", "send", "actuate", "run_scene", "test", "identify_module", "scan", "send_ir"}
    public = {n for n in dir(sim) if not n.startswith("_")}
    assert not public & forbidden


def test_phy03_actuation_entry_point_is_counted(clock) -> None:  # type: ignore[no-untyped-def]
    """The counter works (so a zero in programming tests is meaningful)."""
    s = Simulator(clock)
    s._actuate("probe")
    assert s.physical_effects.count == 1
    assert s.physical_effects.log == ["probe"]


def test_simulator_external_change_validates_actions(sim: Simulator, target: TargetRef) -> None:
    from hermes_homemanager.errors import HhmError

    ke = KeyEvent(module_id="mod-a01", input_index=1, event=KeyEventKind.HOLD)
    with pytest.raises(HhmError):
        sim.inject_external_change(
            target.system_code,
            ke,
            ActionList(actions=(Action(device_id="dev-x", action_code="ON", environment_id="e"),)),
        )


def test_identity_letter_variants() -> None:
    assert synthetic_identity("B").login == "demo-b"
