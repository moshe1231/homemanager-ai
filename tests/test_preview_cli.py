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
        "plan": plan,
        "hash": sha256_hex(plan),
        "diff": [{"before": [], "after": [1]}],
        "exclusions": [],
        "explanations": ["motivo"],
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
