"""Synthetic, read-only engineering preview: public Python contract (no CLI)."""

from __future__ import annotations

import pytest


@pytest.mark.parametrize(
    ("project", "code"),
    [
        ("real", "UNSAFE_TARGET"),
        ("SYS-DEMO-A", "AMBIGUOUS_TARGET"),
        ("ambiguous", "AMBIGUOUS_TARGET"),
        ("../system-a", "UNKNOWN_PROJECT"),
        (None, "UNKNOWN_PROJECT"),
    ],
)
def test_selector_never_falls_back_to_demo(project, code):
    from hermes_homemanager.preview import PreviewError, build_preview

    with pytest.raises(PreviewError) as exc:
        build_preview(project)
    assert isinstance(exc.value, ValueError)
    assert exc.value.code == code


def test_fixture_positions_and_unresolved_links_never_silently_repaired(system_a):
    from hermes_homemanager.preview_topology import read_topology

    topology = read_topology(system_a[0])
    suite = [p for p in topology.positions if p.keypad_id == "KP-SUITE-A"]
    assert [(p.button, p.position, p.icon) for p in suite] == [
        (1, 1, "luz"),
        (3, 2, "tv"),
        (2, 3, "ar"),
        (4, 4, "desligar-ambiente"),
    ]
    assert [p.issues for p in suite] == [(), ("E3",), ("E2",), ("E4",)]
    assert [(link.module_id, link.index) for link in suite[2].links] == [("mod-a02", 2), ("mod-a02", 3)]
    assert {(p.keypad_id, p.button) for p in topology.positions if "E1" in p.issues} == {
        ("KP-SALA-1", 1),
        ("KP-SALA-1", 2),
        ("KP-SALA-2", 1),
        ("KP-SALA-2", 2),
    }
    assert {p.keypad_id for p in topology.positions if "E4" in p.issues} == {"KP-SUITE-A", "KP-COZINHA"}
    assert {p.keypad_id for p in topology.positions if "E5" in p.issues} == {"KP-HALL"}
    assert {p.keypad_id for p in topology.positions if "E6" in p.issues} == {"KP-VARANDA"}
    assert all(p.issues for p in topology.positions if len(p.links) != 1)


def test_default_plan_uses_complete_snapshot_and_never_writes(sim, target, monkeypatch):
    import json

    from hermes_homemanager.connector import Simulator
    from hermes_homemanager.domain import ProgrammingPlan
    from hermes_homemanager.preview import build_preview

    def forbidden(*args, **kwargs):
        pytest.fail("preview reached a mutation or actuation path")

    for method in ("write_key_event", "inject_external_change", "_actuate"):
        monkeypatch.setattr(Simulator, method, forbidden)
    result = build_preview()
    assert result["valid"] is True and result["physical_effects"] == 0
    assert build_preview() == result == build_preview(intent=json.loads(json.dumps(result["intent"])))
    inv = sim.inventory(target)
    snap = sim.snapshot(target)
    plan = ProgrammingPlan.model_validate(result["plan"])
    assert plan.target == inv.system and plan.reference_snapshot_digest == snap.digest
    assert result["inventory"] == inv.model_dump(mode="json")
    assert plan.plan_hash == result["hash"]
    assert [
        (o.key_event.key, o.kind.value, o.intended.actions[0].device_id, o.intended.actions[0].action_code)
        for o in plan.operations
    ] == [("mod-a01/4/click", "REPLACE", "dev-a0108", "OPEN"), ("mod-a01/4/hold", "CREATE", "dev-a0108", "STOP")]
    assert all(o.expected_before == snap.get(o.key_event) for o in plan.operations)
    assert result["diff"] == [
        {
            "key": o.key_event.key,
            "before": o.expected_before.model_dump(mode="json"),
            "after": o.intended.model_dump(mode="json"),
        }
        for o in plan.operations
    ]


@pytest.fixture
def demo_intent():
    from hermes_homemanager.preview import build_preview

    return build_preview()["intent"]


@pytest.mark.parametrize(
    "path,value,expected",
    [
        ((), "acione a persiana", "INVALID_INTENT"),
        (("operation",), "device.actuate", "INVALID_INTENT"),
        (("target", "login"), "demo-b", "TARGET_MISMATCH"),
        (("target", "interface_version"), "SIM-2", "TARGET_MISMATCH"),
        (("target", "system_code"), "SYS-DEMO-B", "TARGET_MISMATCH"),
        (("target", "origin"), "https://other.invalid", "TARGET_MISMATCH"),
        (("target", "integrator_account"), None, "TARGET_MISMATCH"),
        (("bindings", 0, "expected_before"), [], "INVALID_INTENT"),
        (("bindings", 0, "button"), True, "INVALID_INTENT"),
        (("bindings", 0, "button"), "4", "INVALID_INTENT"),
        (("bindings", 0, "event"), "run_scene", "INVALID_INTENT"),
        (("bindings", 0, "button"), 2, "INVALID_ACTION"),  # E1 does not excuse a shade action on a light
        (("bindings", 0, "button"), 7, "UNRESOLVED_POSITION"),
        (("bindings", 0, "actions", 0, "execute"), True, "INVALID_INTENT"),
        (("bindings", 0, "actions", 0, "device_id"), "dev-unknown", "INVALID_ACTION"),
        (("bindings", 0, "actions", 0, "action_code"), "ACTUATE", "INVALID_ACTION"),
        (("bindings", 0, "actions", 0, "environment_id"), "env-01", "INVALID_ACTION"),
        (
            ("bindings", 0, "actions", 0),
            {"device_id": "dev-a0210", "action_code": "OPEN", "environment_id": "env-01"},
            "INVALID_ACTION",
        ),
    ],
)
def test_untrusted_intent_is_not_an_instruction_channel(demo_intent, path, value, expected):
    from hermes_homemanager.preview import PreviewError, build_preview

    obj = demo_intent
    for key in path[:-1]:
        obj = obj[key]
    if path:
        obj[path[-1]] = value
    with pytest.raises(PreviewError) as exc:
        build_preview(intent=demo_intent if path else value)
    assert exc.value.code == expected


def test_limits_and_non_json_containers(demo_intent):
    from hermes_homemanager.domain import Action
    from hermes_homemanager.domain.plan import MAX_OPERATIONS_PER_PLAN
    from hermes_homemanager.domain.system import MAX_ACTIONS_PER_EVENT
    from hermes_homemanager.preview import PreviewError, build_preview

    row = demo_intent["bindings"][0]
    for rows in (
        [],
        [row] * (MAX_OPERATIONS_PER_PLAN + 1),
        (row,),
        [dict(row, actions=row["actions"] * (MAX_ACTIONS_PER_EVENT + 1))],
        [dict(row, actions=[Action.model_validate(row["actions"][0])])],
    ):
        with pytest.raises(PreviewError) as exc:
            build_preview(intent=dict(demo_intent, bindings=rows))
        assert exc.value.code == "INVALID_INTENT"


def test_duplicate_event_is_ambiguous_even_if_one_row_is_a_noop(demo_intent):
    from hermes_homemanager.preview import PreviewError, build_preview

    hold = demo_intent["bindings"][1]
    demo_intent["bindings"].append(dict(hold, actions=[]))
    with pytest.raises(PreviewError) as exc:
        build_preview(intent=demo_intent)
    assert exc.value.code == "AMBIGUOUS_INTENT"


@pytest.mark.parametrize(
    "selector,code",
    [
        ({"keypad_id": "KP-MISSING"}, "UNRESOLVED_POSITION"),
        ({"keypad_id": "KP-SUITE-A", "button": 2}, "UNRESOLVED_POSITION"),
        ({"keypad_id": "KP-COZINHA", "button": 1}, "INVALID_ACTION"),
    ],
)
def test_partial_plan_does_not_hide_bad_binding(demo_intent, selector, code):
    from hermes_homemanager.preview import PreviewError, build_preview

    e4 = {"keypad_id": "KP-COZINHA", "button": 1, "event": "hold", "actions": []}
    bad = dict(demo_intent["bindings"][0], **selector)
    demo_intent["bindings"].extend([e4, bad])
    with pytest.raises(PreviewError) as exc:
        build_preview(intent=demo_intent)
    assert exc.value.code == code


def test_disputed_event_equal_to_snapshot_is_still_pending(demo_intent):
    from hermes_homemanager.preview import build_preview

    row = {"keypad_id": "KP-SALA-2", "button": 1, "event": "hold", "actions": []}
    result = build_preview(intent=dict(demo_intent, bindings=[row]))
    assert result["plan"] is None and result["hash"] is None and result["diff"] == []
    assert result["assessment"]["status"] == "FIELD_PENDING" and not result["assessment"]["already_conforming"]
    assert result["assessment"]["pending"][0]["code"] == "E1"


def test_preview_accounts_for_each_event_and_preserves_field_evidence(sim, target):
    from hermes_homemanager.domain import ProgrammingPlan
    from hermes_homemanager.preview import build_preview

    result = build_preview()
    plan = ProgrammingPlan.model_validate(result["plan"])
    all_events = sim.snapshot(target).as_mapping()
    excluded = {x.key_event.key: x.reason for x in plan.exclusions}
    assert set(excluded) == set(all_events) - {o.key_event.key for o in plan.operations}
    assert len(plan.exclusions) == len(excluded)
    assert result["exclusions"] == result["plan"]["exclusions"]
    for key, issue in [("mod-a01/2", "E1"), ("mod-a02/2", "E2"), ("mod-a02/3", "E2"), ("mod-a02/9", "E4")]:
        for event in ("click", "hold"):
            assert issue in excluded[f"{key}/{event}"]
    assert {f["code"] for f in result["findings"]} >= {"E1", "E2", "E3", "E4", "E5", "E6"}
    assert all(f["reason"] and f["keypad_id"] and f["button"] for f in result["findings"])
    p = next(p for p in result["positions"] if p["keypad_id"] == "KP-SALA-1" and p["button"] == 4)
    assert p["position"] == 4 and p["icon"] == "cortina-abrir"
    assert p["events"] == {"click": ["mod-a01/4/click"], "hold": ["mod-a01/4/hold"]}
    assert all(o.justification in result["explanations"] for o in plan.operations)
    assert "sem execução" in result["report"] and "2 operações" in result["report"]


def test_alternative_intent_changes_only_requested_event_and_noop_is_explained(demo_intent):
    from hermes_homemanager.preview import build_preview

    for b in demo_intent["bindings"]:
        b["actions"] = []
    result = build_preview(intent=demo_intent)
    (op,) = result["plan"]["operations"]
    assert op["kind"] == "REMOVE" and op["intended"] == {"actions": []}
    assert result["hash"] != build_preview()["hash"]
    assert len(result["diff"]) == 1
    ex = next(x for x in result["exclusions"] if x["key_event"] == dict(op["key_event"], event="hold"))
    assert "conforme" in ex["reason"]
    noop = build_preview(intent=dict(demo_intent, bindings=demo_intent["bindings"][1:]))
    assert noop["diff"] == [] and noop["plan"] is None and noop["hash"] is None
    assert noop["valid"] is False and len(noop["exclusions"]) == len(noop["snapshot"]["states"]) == 66
    assert noop["assessment"]["status"] == "NO_CHANGES" and not noop["assessment"]["pending"]
    (confirmed,) = noop["assessment"]["already_conforming"]
    assert confirmed["key"] == "mod-a01/4/hold" and confirmed["actions"] == []
    assert "conforme" in noop["report"] and "mod-a01/4/hold" in noop["report"]


@pytest.mark.parametrize("source", ["identify", "inventory", "snapshot", "incomplete_snapshot"])
def test_wrong_authoritative_identity_or_scope_cannot_produce_valid_plan(monkeypatch, source):
    from hermes_homemanager.connector import Simulator
    from hermes_homemanager.fixtures import synthetic_identity
    from hermes_homemanager.preview import PreviewError, build_preview

    wrong = synthetic_identity().model_copy(update={"login": "demo-b"})
    method = "snapshot" if source == "incomplete_snapshot" else source
    original = getattr(Simulator, method)

    def replaced(self, ref):
        value = original(self, ref)
        if source == "identify":
            return wrong
        if source == "incomplete_snapshot":
            return value.model_copy(update={"states": value.states[:-1]})
        return value.model_copy(update={"system": wrong})

    monkeypatch.setattr(Simulator, method, replaced)
    with pytest.raises(PreviewError) as exc:
        build_preview()
    assert exc.value.code == ("INVALID_SNAPSHOT" if source == "incomplete_snapshot" else "TARGET_MISMATCH")


def test_read_only_policy_is_enforced_before_connector_reads(monkeypatch):
    from hermes_homemanager.connector import Simulator
    from hermes_homemanager.policy import GrantSet
    from hermes_homemanager.preview import PreviewError, build_preview

    monkeypatch.setattr(GrantSet, "levels", lambda *args: frozenset())
    monkeypatch.setattr(Simulator, "identify", lambda *args: pytest.fail("read without L0"))
    monkeypatch.setattr(Simulator, "inventory", lambda *args: pytest.fail("read without L1"))
    with pytest.raises(PreviewError) as exc:
        build_preview()
    assert exc.value.code == "POLICY_DENIED"


def test_audit_summarizes_only_actual_read_decisions():
    from hermes_homemanager.audit import AuditDigest
    from hermes_homemanager.fixtures import synthetic_identity
    from hermes_homemanager.preview import build_preview

    evidence = build_preview()["audit"]
    assert evidence["system_digest"] == AuditDigest(synthetic_identity().digest).hexdigest
    assert [(d["operation_id"], d["allowed"], d["effect_class"]) for d in evidence["decisions"]] == [
        ("systems.describe", True, "READ"),
        ("inventory.read", True, "READ"),
        ("snapshot.take", True, "READ"),
    ]


@pytest.mark.parametrize(
    "tamper", ["reference", "target", "before", "after", "operation", "key_event", "omit", "exclusions"]
)
def test_structurally_valid_plan_must_match_authoritative_sources(monkeypatch, tamper):
    from hermes_homemanager import preview
    from hermes_homemanager.domain import ProgrammingPlan

    compile_plan = preview._compile

    def swapped_plan(*args, **kwargs):
        doc = compile_plan(*args, **kwargs).model_dump(mode="json")
        op = doc["operations"][0]
        if tamper == "reference":
            doc["reference_snapshot_digest"] = "0" * 64
        elif tamper == "target":
            doc["target"]["login"] = "demo-b"
        elif tamper == "before":
            op["expected_before"]["actions"][0]["action_code"] = "OFF"
        elif tamper == "after":
            op["intended"]["actions"][0]["action_code"] = "UNKNOWN"
        elif tamper == "operation":
            op["operation"] = "device.actuate"
        elif tamper == "key_event":
            op["key_event"]["input_index"] = 64
        elif tamper == "omit":
            doc["operations"].pop()
        else:
            doc["exclusions"].pop()
        return ProgrammingPlan.model_validate(doc)  # structurally valid, *not* authoritative

    monkeypatch.setattr(preview, "_compile", swapped_plan)
    with pytest.raises(preview.PreviewError) as exc:
        preview.build_preview()
    assert exc.value.code == "INVALID_PLAN"


def test_project_code_prefix_is_ambiguous_not_a_registry_lookup():
    from hermes_homemanager.preview import PreviewError, build_preview

    with pytest.raises(PreviewError) as exc:
        build_preview("SYS-DEMO")
    assert exc.value.code == "AMBIGUOUS_TARGET"


@pytest.mark.parametrize(
    "button,device_id,action_code",
    [(4, "dev-air037", "POWER_OFF"), (6, "dev-a0108", "CLOSE"), (6, "dev-a0110", "TOGGLE")],
)
def test_incompatible_artwork_and_contextual_power_refused(demo_intent, button, device_id, action_code):
    from hermes_homemanager.preview import PreviewError, build_preview

    row = demo_intent["bindings"][0]
    row["button"] = button
    row["actions"][0].update(device_id=device_id, action_code=action_code)
    with pytest.raises(PreviewError) as exc:
        build_preview(intent=demo_intent)
    assert exc.value.code == "INVALID_ACTION"


def test_report_explains_changes_and_field_pending_in_portuguese():
    from hermes_homemanager.preview import build_preview

    report = build_preview()["report"]
    for text in ("KP-SALA-1", "mod-a01/4/click", "mod-a01/4/hold", "dev-a0108", "OPEN", "STOP", "E4", "compartilhada"):
        assert text in report


def test_action_order_matters_but_binding_order_does_not(demo_intent):
    from hermes_homemanager.preview import build_preview

    click = demo_intent["bindings"][0]
    click["actions"].append(dict(click["actions"][0], device_id="dev-a0211"))
    result = build_preview(intent=demo_intent)
    assert result["diff"][0]["after"]["actions"] == click["actions"]
    demo_intent["bindings"].reverse()
    assert build_preview(intent=demo_intent)["hash"] == result["hash"]
    click["actions"].reverse()
    assert build_preview(intent=demo_intent)["hash"] != result["hash"]


def test_packaged_evidence_is_identical_to_versioned_fixtures():
    from importlib.resources import files
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "fixtures" / "synthetic"
    data = files("hermes_homemanager").joinpath("preview_data")
    for path in [root / "topologies/system-a-topology.csv", root / "customizations/system-a-keypads.json"]:
        assert data.joinpath(path.name).read_bytes() == path.read_bytes()
