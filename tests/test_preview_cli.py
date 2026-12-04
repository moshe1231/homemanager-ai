"""Public CLI contracts. No simulator, network, credentials or user files required."""

from __future__ import annotations

import io
import json
import subprocess
import sys
from collections.abc import Callable
from types import ModuleType
from typing import Any

import pytest

from hermes_homemanager import __version__, cli
from hermes_homemanager.domain.canonical import sha256_hex


def test_standalone_version_without_engine() -> None:
    result = subprocess.run(
        [sys.executable, "-B", "-m", "hermes_homemanager.cli", "--version", "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert not result.stderr
    assert json.loads(result.stdout) == {"schema_version": 1, "ok": True, "version": __version__}


class PreviewError(ValueError):
    code = "INVALID_INTENT"
    internal = False


def build_preview(project: str = "system-a", intent: object = None) -> dict[str, Any]:
    assert project == "system-a"
    if intent is None:
        intent = {"mode": "default"}
    if not isinstance(intent, dict) or set(intent) != {"mode"}:
        raise PreviewError("message-must-not-escape")
    target = {"system_code": "A", "login": "synthetic", "interface_version": "test", "origin": "https://a.invalid"}
    plan = {"target": target, "operations": [{"order": 1, "mode": intent["mode"]}]}
    return {
        "intent": intent,
        "inventory": {"system": target},
        "findings": [],
        "assessment": {"status": "PLANNED", "already_conforming": [], "pending": []},
        "plan": plan,
        "hash": sha256_hex(plan),
        "diff": [{"before": [], "after": [1]}],
        "exclusions": [],
        "explanations": ["motivo"],
        "operation_summaries": ["operação"],
        "report": "resumo",
        "valid": True,
        "physical_effects": 0,
    }


@pytest.fixture
def engine(monkeypatch: pytest.MonkeyPatch) -> None:
    module = ModuleType("hermes_homemanager.preview")
    monkeypatch.setattr(module, "build_preview", build_preview, raising=False)
    monkeypatch.setattr(module, "PreviewError", PreviewError, raising=False)
    monkeypatch.setitem(sys.modules, module.__name__, module)


Invoke = Callable[..., tuple[int, str, str]]


@pytest.fixture
def invoke(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> Invoke:
    def run(*args: str, data: bytes | None = None) -> tuple[int, str, str]:
        # pytest's default stdin fails on any read; only explicit input gets a stream.
        with monkeypatch.context() as m:
            if data is not None:
                m.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(data)))
            rc = cli.main(args)
        captured = capsys.readouterr()
        return rc, captured.out, captured.err

    return run


@pytest.mark.usefixtures("engine")
@pytest.mark.parametrize(
    "command,key",
    [
        ("doctor", "valid"),
        ("inventory", "inventory"),
        ("analyze", "findings"),
        ("plan", "plan"),
        ("validate", "valid"),
        ("hash", "hash"),
        ("diff", "diff"),
        ("report", "report"),
    ],
)
def test_views(invoke: Invoke, command: str, key: str) -> None:
    rc, stdout, stderr = invoke("--json", command, "--project", "system-a")
    assert rc == 0 and not stderr
    doc = json.loads(stdout)
    assert doc["schema_version"] == 1 and doc["ok"] is True and doc["command"] == command
    assert doc["project"] == "system-a" and doc["physical_effects"] == 0
    assert doc[key] == build_preview()[key]


@pytest.mark.usefixtures("engine")
def test_portuguese_and_help(invoke: Invoke) -> None:
    rc, out, err = invoke("report")
    assert rc == 0 and not err and "Relatório" in out and "resumo" in out
    rc, out, err = invoke("plan", "--help")
    assert rc == 0 and not err and "Uso:" in out and "--intent -" in out


@pytest.mark.usefixtures("engine")
@pytest.mark.parametrize(
    "body,code",
    [
        (b'{"mode":1,"mode":2}', "DUPLICATE_KEY"),
        (rb'{"mode":[{"a":1,"\u0061":2}]}', "DUPLICATE_KEY"),
        (b'{"mode":NaN}', "NON_FINITE_NUMBER"),
        (b'{"mode":-Infinity}', "NON_FINITE_NUMBER"),
        (b'{"mode":1e9999}', "NON_FINITE_NUMBER"),
        (b'{"mode":' + str(2**53).encode() + b"}", "NUMBER_OUT_OF_RANGE"),
        (b'{"mode":' + b"9" * 5000 + b"}", "NUMBER_OUT_OF_RANGE"),
        (b'{"mode":0.1}', "NON_INTEGER_NUMBER"),
        (b"null", "INVALID_DOCUMENT"),
        (b"[]", "INVALID_DOCUMENT"),
        (b"{}{}", "INVALID_JSON"),
        (b'{"x":"\xff"}', "INVALID_JSON"),
        (rb'{"mode":"\ud800"}', "INVALID_JSON"),
        (b'{"mode":' + b"[" * 1024 + b"]" * 1024 + b"}", "INPUT_TOO_DEEP"),
        (b" " * 262145, "INPUT_TOO_LARGE"),
        (b'{"unrecognized":"message-must-not-escape"}', "INVALID_INTENT"),
    ],
)
def test_stdin_failure_is_typed(invoke: Invoke, body: bytes, code: str) -> None:
    rc, out, err = invoke("plan", "--intent", "-", "--json", data=body)
    assert rc == 2 and not err
    assert json.loads(out) == {"schema_version": 1, "ok": False, "error": {"code": code}}


@pytest.mark.parametrize(
    "args",
    [
        ["apply"],
        ["plan", "--project", "system-b"],
        ["plan", "--project", "system-a", "--project", "system-a"],
        ["--project", "system-b", "plan", "--project", "system-a"],
        ["plan", "--proj", "system-a"],
        ["plan", "--intent", "/path-is-not-read"],
        ["validate", "--plan", "@not-read"],
        ["hash", "--real"],
        ["export", "--output", "not-written"],
        ["doctor", "--token", "not-echoed"],
        ["report", "system-a"],
        ["validate", "--plan", "-", "--intent", "-"],
        ["plan", "--plan", "-"],
        ["--version", "apply"],
    ],
)
def test_closed_cli_rejects_before_reading_stdin(invoke: Invoke, args: list[str]) -> None:
    rc, out, err = invoke(*args, "--json")
    assert rc == 2 and not err
    assert json.loads(out)["error"]["code"] in {"INVALID_ARGUMENTS", "STDIN_ONLY", "INVALID_PROJECT"}
    assert all(fragment not in out for fragment in ("not-read", "not-written", "not-echoed"))


def test_human_errors_do_not_echo_arguments(invoke: Invoke) -> None:
    rc, out, err = invoke("plan", "--credential", "never-print-this")
    assert rc == 2 and not out and "Falha" in err and "never-print-this" not in err


@pytest.mark.usefixtures("engine")
def test_export_round_trip_custom_intent(invoke: Invoke) -> None:
    intent = {"mode": "alternative"}
    rc, out, err = invoke("export", "--intent", "-", data=json.dumps(intent).encode())
    assert rc == 0 and not err
    exported = json.loads(out)
    assert exported["plan"] == build_preview(intent=intent)["plan"] and exported["intent"] == intent
    rc, out, err = invoke("validate", "--plan", "-", "--json", data=out.encode())
    assert rc == 0 and not err
    assert json.loads(out)["valid"] is True and json.loads(out)["hash"] == exported["hash"]


def test_existing_unambiguous_v1_export_still_replays(invoke: Invoke) -> None:
    rc, out, err = invoke("export")
    assert rc == 0 and not err
    current = json.loads(out)
    v1 = {
        key: current[key]
        for key in (
            "schema_version",
            "ok",
            "command",
            "mode",
            "project",
            "physical_effects",
            "target",
            "intent",
            "plan",
            "hash",
        )
    }
    v1["export_digest"] = sha256_hex(v1)
    rc, out, err = invoke("validate", "--plan", "-", "--json", data=json.dumps(v1).encode())
    assert rc == 0 and not err and json.loads(out)["hash"] == current["hash"]


@pytest.mark.usefixtures("engine")
@pytest.mark.parametrize(
    "mutation", ["type", "forged_hash", "target", "intent", "project", "extra", "version", "hash_only"]
)
def test_validate_checks_entire_fresh_document(invoke: Invoke, mutation: str) -> None:
    rc, out, _ = invoke("export", "--json")
    assert rc == 0
    doc = json.loads(out)
    if mutation == "type":
        doc["plan"]["operations"][0]["order"] = True  # True == 1 in Python, but not in canonical JSON
    elif mutation == "forged_hash":
        doc["plan"]["operations"] = []
        doc["hash"] = sha256_hex(doc["plan"])
    elif mutation == "target":
        doc["plan"]["target"]["interface_version"] = "different"
        doc["target"] = doc["plan"]["target"]
        doc["hash"] = sha256_hex(doc["plan"])
    elif mutation == "intent":
        doc["intent"]["mode"] = "alternative"
    elif mutation == "project":
        doc["project"] = "system-b"
    elif mutation == "extra":
        doc["authorized"] = True
    elif mutation == "version":
        doc["schema_version"] = True
    else:
        doc = {"hash": doc["hash"]}
    if mutation in {"forged_hash", "target", "type"}:
        # Both public checksums can be recalculated by anyone. Even an internally
        # consistent forged export must be refused against the fresh preview.
        del doc["export_digest"]
        doc["export_digest"] = sha256_hex(doc)
    rc, out, err = invoke("validate", "--json", "--plan", "-", data=json.dumps(doc).encode())
    assert rc == 3 and not err and json.loads(out)["error"]["code"] == "PLAN_MISMATCH"


def test_integrated_synthetic_views_and_replay(invoke: Invoke) -> None:
    """Exercise the shipped engine, with no CLI seam and only the bundled fixture."""
    rc, exported, err = invoke("export")
    assert rc == 0 and not err
    doc = json.loads(exported)
    assert doc["target"] == doc["plan"]["target"] == doc["intent"]["target"]
    assert doc["hash"] == sha256_hex(doc["plan"])
    for command in ("doctor", "inventory", "analyze", "plan", "validate", "hash", "diff", "report"):
        rc, out, err = invoke(
            command, "--project", "system-a", "--json", "--intent", "-", data=json.dumps(doc["intent"]).encode()
        )
        result = json.loads(out)
        assert rc == 0 and not err and result["physical_effects"] == 0 and result["ok"]
        assert result["mode"] == "SIMULADOR"
        if command == "inventory":
            snapshot = result["snapshot"]
            assert len(snapshot["states"]) == 66
            assert result["positions"]
        rc, human, err = invoke(command)
        assert rc == 0 and not err and "Efeitos físicos: 0" in human
    rc, out, err = invoke("validate", "--plan", "-", "--json", data=exported.encode())
    assert rc == 0 and not err and json.loads(out)["hash"] == doc["hash"]

    # Reordering the bindings leaves the compiled plan/hash unchanged. Validation
    # must still notice a change to the intent associated with that export.
    doc["intent"]["bindings"].reverse()
    rc, out, err = invoke("validate", "--plan", "-", "--json", data=json.dumps(doc).encode())
    assert rc == 3 and not err and json.loads(out)["error"]["code"] == "PLAN_MISMATCH"


def test_validate_strict_decoder(invoke: Invoke) -> None:
    rc, out, err = invoke("validate", "--plan", "-", "--json", data=b'{"plan":{"hash":1,"hash":2}}')
    assert rc == 2 and not err and json.loads(out)["error"]["code"] == "DUPLICATE_KEY"


@pytest.mark.parametrize("mutation", ["action", "selector", "target", "conforming", "pending", "null_intent", "list"])
def test_semantically_invalid_export_is_not_a_decoder_error(invoke, mutation, e4):
    rc, out, err = invoke("export")
    assert rc == 0 and not err
    doc = json.loads(out)
    intent = doc["intent"]
    if mutation == "action":
        intent["bindings"][0]["actions"][0]["action_code"] = "UNKNOWN"
    elif mutation == "selector":
        intent["bindings"][0]["keypad_id"] = "KP-MISSING"
    elif mutation == "target":
        intent["target"]["login"] = "demo-b"
    elif mutation == "conforming":
        intent["bindings"] = [dict(intent["bindings"][1], actions=[])]
    elif mutation == "pending":
        intent["bindings"] = [e4]
    elif mutation == "null_intent":
        doc["intent"] = None
    else:
        doc = []
    rc, out, err = invoke("validate", "--plan", "-", "--json", data=json.dumps(doc).encode())
    assert rc == 3 and not err and json.loads(out)["error"]["code"] == "PLAN_MISMATCH"


def test_validate_replay_internal_read_failure_not_plan_mismatch(invoke, monkeypatch):
    from hermes_homemanager.connector import Simulator
    from hermes_homemanager.fixtures import synthetic_identity

    rc, doc, err = invoke("export")
    assert rc == 0 and not err
    wrong = synthetic_identity().model_copy(update={"login": "demo-b"})
    monkeypatch.setattr(Simulator, "identify", lambda *args: wrong)
    rc, out, err = invoke("validate", "--plan", "-", "--json", data=doc.encode())
    assert rc == 1 and not err and not json.loads(out)["ok"]


@pytest.mark.parametrize("command", ["plan", "report"])
def test_human_ordered_transitions_and_rooms(invoke, fixture_intent, command):
    click = fixture_intent["bindings"][0]
    click["actions"].insert(0, dict(click["actions"][0], device_id="dev-a0211"))
    rc, out, err = invoke(command, "--intent", "-", data=json.dumps(fixture_intent).encode())
    assert rc == 0 and not err
    (click_line,) = (s for s in out.splitlines() if "mod-a01/4/click" in s)
    (hold_line,) = (s for s in out.splitlines() if "mod-a01/4/hold" in s)
    assert all(s in click_line for s in ("Clique", "REPLACE", "TOGGLE", "OPEN"))
    assert click_line.index("dev-a0104") < click_line.index("Escritorio") < click_line.index("dev-a0211")
    assert click_line.index("dev-a0211") < click_line.index("dev-a0108") < click_line.rindex("Sala")
    assert all(s in hold_line for s in ("Pressão longa", "CREATE", "sem ação", "STOP", "Sala"))
    click["actions"].clear()
    rc, out, err = invoke(command, "--intent", "-", data=json.dumps(fixture_intent).encode())
    assert rc == 0 and not err
    assert any(
        all(s in line for s in ("Clique", "REMOVE", "Escritorio", "depois: sem ação")) for line in out.splitlines()
    )


def test_analysis_counts_findings_and_affected_keys_separately(invoke):
    rc, out, err = invoke("analyze", "--json")
    assert rc == 0 and not err
    doc = json.loads(out)
    rows = doc["findings"]
    counts = doc["finding_counts"]
    assert counts["records"] == len(rows) == 19
    assert counts["distinct_buttons"] == len({(r["keypad_id"], r["button"]) for r in rows}) == 17
    rc, human, err = invoke("analyze")
    assert rc == 0 and not err and "19 achados em 17 teclas distintas" in human


def test_human_inventory_names_hardware_and_distinguishes_events_from_actions(invoke):
    rc, out, err = invoke("inventory")
    assert rc == 0 and not err
    assert "HomePads: 6" in out and "KP-SALA-1" in out and "KP-HALL" in out
    assert "mod-a01" in out and "12 saídas" in out
    assert "Eventos lógicos no snapshot: 66 (33 de clique, 33 de pressão longa)" in out
    assert "eventos sem ação" in out  # a slot present in the snapshot is not necessarily programmed


def test_human_inventory_separates_unordered_records(invoke):
    rc, out, err = invoke("inventory")
    assert rc == 0 and not err
    assert "Posições em ordem física: 20" in out and "Registros sem ordem física: 2" in out


@pytest.fixture
def fixture_intent(invoke: Invoke) -> dict[str, Any]:
    rc, out, err = invoke("export")
    assert rc == 0 and not err
    return json.loads(out)["intent"]


def test_conforming_observation_is_not_a_plan(invoke: Invoke, fixture_intent: dict[str, Any]) -> None:
    hold = dict(fixture_intent["bindings"][1], actions=[])
    data = json.dumps(dict(fixture_intent, bindings=[hold])).encode()
    for command in ("inventory", "doctor", "analyze", "report", "diff"):
        rc, out, err = invoke(command, "--intent", "-", "--json", data=data)
        assert rc == 0 and not err
        doc = json.loads(out)
        assert doc["assessment"]["status"] == "NO_CHANGES" and doc["physical_effects"] == 0
        assert doc["assessment"]["already_conforming"][0]["key"] == "mod-a01/4/hold"
        if command == "diff":
            assert doc["diff"] == []
    for command in ("export", "plan", "hash", "validate"):
        rc, out, err = invoke(command, "--intent", "-", "--json", data=data)
        assert rc == 2 and not err and json.loads(out)["error"]["code"] == "NO_CHANGES"
        assert "hash" not in json.loads(out) and "plan" not in json.loads(out)


@pytest.fixture
def e4() -> dict[str, Any]:
    return {
        "keypad_id": "KP-COZINHA",
        "button": 1,
        "event": "hold",
        "actions": [{"device_id": "dev-a0109", "action_code": "LEVEL_50", "environment_id": "env-01"}],
    }


def test_conflict_export_covers_only_independent_work(invoke, fixture_intent, e4):
    fixture_intent["bindings"].insert(0, e4)
    data = json.dumps(fixture_intent).encode()
    rc, out, err = invoke("export", "--intent", "-", data=data)
    assert rc == 0 and not err
    doc = json.loads(out)
    assert doc["assessment"]["status"] == "PARTIAL_PLAN" and doc["physical_effects"] == 0
    (pending,) = doc["assessment"]["pending"]
    assert (pending["key"], pending["keypad_id"], pending["button"], pending["code"]) == (
        "mod-a02/9/hold",
        "KP-COZINHA",
        1,
        "E4",
    )
    assert doc["intent"] == fixture_intent
    plan = doc["plan"]
    assert [op["key_event"] for op in plan["operations"]] == [
        {"module_id": "mod-a01", "input_index": 4, "event": event} for event in ("click", "hold")
    ]
    excluded = [
        x for x in plan["exclusions"] if x["key_event"]["module_id"] == "mod-a02" and x["key_event"]["input_index"] == 9
    ]
    assert {x["key_event"]["event"] for x in excluded} == {"click", "hold"}
    assert all("E4" in x["reason"] for x in excluded)
    assert any("KP-COZINHA" in x["reason"] and "pendente" in x["reason"] for x in excluded)
    rc, validated, err = invoke("validate", "--plan", "-", "--json", data=out.encode())
    assert rc == 0 and not err and json.loads(validated)["assessment"] == doc["assessment"]
    del doc["assessment"], doc["export_digest"]
    doc["export_digest"] = sha256_hex(doc)
    rc, denied, err = invoke("validate", "--plan", "-", "--json", data=json.dumps(doc).encode())
    assert rc == 3 and not err and json.loads(denied)["error"]["code"] == "PLAN_MISMATCH"
    for command in ("plan", "report"):
        rc, human, err = invoke(command, "--intent", "-", data=data)
        assert rc == 0 and not err and "não atendida" in human and "mod-a02/9/hold" in human


@pytest.mark.parametrize("include_conforming", [False, True])
def test_pending_with_no_plannable_work_is_not_conforming(invoke, fixture_intent, e4, include_conforming):
    hold = dict(fixture_intent["bindings"][1], actions=[])
    data = json.dumps(dict(fixture_intent, bindings=[e4, hold] if include_conforming else [e4])).encode()
    for command in ("export", "plan", "doctor", "analyze", "report", "diff"):
        rc, out, err = invoke(command, "--intent", "-", "--json", data=data)
        doc = json.loads(out)
        assert not err
        if command in ("plan", "export"):
            assert rc == 2 and doc["error"]["code"] == "FIELD_PENDING"
            assert "plan" not in doc and "hash" not in doc
        else:
            assert rc == 0 and doc["assessment"]["status"] == "FIELD_PENDING"
        assert len(doc["assessment"]["already_conforming"]) == int(include_conforming)
        assert [p["key"] for p in doc["assessment"]["pending"]] == ["mod-a02/9/hold"]
        if command == "report":
            assert "não atendida" in doc["report"]
        if command == "diff":
            assert doc["diff"] == []


def test_no_backend_is_not_a_fake_success(invoke: Invoke, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "hermes_homemanager.preview", None)
    rc, out, err = invoke("doctor", "--json")
    assert rc == 1 and not err and json.loads(out)["error"]["code"] == "PREVIEW_UNAVAILABLE"


@pytest.mark.usefixtures("engine")
def test_closed_output_pipe_does_not_raise(monkeypatch: pytest.MonkeyPatch) -> None:
    class ClosedPipe(io.StringIO):
        def write(self, text: str) -> int:
            raise BrokenPipeError

    with monkeypatch.context() as m:
        m.setattr(sys, "stdout", ClosedPipe())
        assert cli.main(["hash", "--json"]) == 1


@pytest.mark.usefixtures("engine")
def test_read_limit_applied_before_parsing(monkeypatch: pytest.MonkeyPatch, invoke: Invoke) -> None:
    class BoundedOnly(io.BytesIO):
        def read(self, size: int | None = -1, /) -> bytes:
            assert size == 262145
            return super().read(size)

    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(BoundedOnly(b" " * 262146)))
    rc, out, err = invoke("validate", "--plan", "-", "--json")
    assert rc == 2 and not err and json.loads(out)["error"]["code"] == "INPUT_TOO_LARGE"


@pytest.mark.usefixtures("engine")
def test_no_file_or_credential_discovery(monkeypatch: pytest.MonkeyPatch, invoke: Invoke) -> None:
    def forbidden(*args: object, **kwargs: object) -> None:
        pytest.fail("CLI attempted external input discovery")

    for name in ("builtins.open", "io.open", "os.open", "os.getenv"):
        monkeypatch.setattr(name, forbidden)
    for args in (("doctor",), ("export", "--intent", "-")):
        rc, _, err = invoke(*args, "--json", data=b'{"mode":"alternative"}')
        assert rc == 0 and not err


@pytest.mark.usefixtures("engine")
def test_engine_exception_is_not_printed(invoke: Invoke, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(**kwargs: object) -> None:
        raise RuntimeError("private-input-marker")

    monkeypatch.setattr(sys.modules["hermes_homemanager.preview"], "build_preview", broken)
    rc, out, err = invoke("validate", "--json")
    assert rc == 1 and not err and "private-input-marker" not in out and "Traceback" not in out
    assert json.loads(out)["error"]["code"] == "INTERNAL_ERROR"
