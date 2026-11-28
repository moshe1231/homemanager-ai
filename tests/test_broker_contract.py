"""BL-201: in-process contract only; no transport, credentials or authority."""

from __future__ import annotations

import json
import runpy
from pathlib import Path
from unittest.mock import Mock

import pytest

from hermes_homemanager.broker_contract import dispatch
from hermes_homemanager.connector import Fault, Simulator, TargetRef
from hermes_homemanager.domain.effects import EffectClass
from hermes_homemanager.errors import ErrorCode, HhmError
from hermes_homemanager.fixtures import generate_system, synthetic_identity
from hermes_homemanager.policy import DEFAULT_CATALOG

REQUEST = b'{"jsonrpc":"2.0","id":7,"method":"inventory.read","params":{"schema_version":1,"project":"system-a"}}'


def test_inventory_is_the_existing_read_on_the_bound_simulator() -> None:

    entry = DEFAULT_CATALOG.get("inventory.read")
    assert entry is not None and entry.available and entry.effect_class is EffectClass.READ
    # A non-default fixture proves the dispatcher does not build a canned preview.
    sim = Simulator(clock=lambda: 0)
    inventory, state = generate_system(42, modules=1)
    sim.add_system(inventory, state)
    target = TargetRef(system_code=inventory.system.system_code)
    expected = sim.inventory(target).model_dump(mode="json")
    response = json.loads(dispatch(REQUEST, sim))
    assert response == {"jsonrpc": "2.0", "id": 7, "result": {"schema_version": 1, "inventory": expected}}
    assert not sim.writes and sim.physical_effects.count == 0


def refused(raw: bytes, rpc_code: int, code: ErrorCode, request_id: int | None) -> None:
    port = Mock(spec_set=Simulator)
    response = json.loads(dispatch(raw, port))
    assert not port.mock_calls
    assert response.keys() == {"jsonrpc", "id", "error"}
    assert response["jsonrpc"] == "2.0" and response["id"] == request_id
    error = response["error"]
    assert error["code"] == rpc_code and error["data"] == {"code": code, "retryable": False}
    assert error["message"] and "never-echo" not in json.dumps(response)


@pytest.mark.parametrize(
    "method",
    [
        "systems.list",
        "logs.read",
        "keyevent.actions.replace",
        "plan.execute",
        "approval.submit",
        "admin.grant",
        "_actuate",
        "write_key_event",
        "never-echo",
    ],
)
def test_method_allowlist_is_closed_before_any_port_call(method: str) -> None:
    refused(REQUEST.replace(b"inventory.read", method.encode()), -32601, ErrorCode.UNKNOWN_OPERATION, 7)


@pytest.mark.parametrize(
    "raw",
    [
        b"[]",
        b"null",
        REQUEST.replace(b'"id":7,', b""),
        REQUEST.replace(b'"id":7', b'"id":true'),
        REQUEST.replace(b'"id":7', b'"id":null'),
        REQUEST.replace(b'"id":7', b'"id":"never-echo"'),
        REQUEST.replace(b'"id":7', b'"id":-1'),
        REQUEST.replace(b'"id":7', b'"id":' + str(2**53).encode()),
        REQUEST.replace(b'"2.0"', b'"1.0"'),
        REQUEST.replace(b'"inventory.read"', b"{}"),
        REQUEST.replace(b'"id":7', b'"id":7,"authorization":"never-echo"'),
    ],
)
def test_bad_envelope_has_no_trusted_id(raw: bytes) -> None:
    refused(raw, -32600, ErrorCode.INVALID_REQUEST, None)


@pytest.mark.parametrize(
    "params",
    [
        {},
        [],
        None,
        {"project": "system-a"},
        {"schema_version": 1},
        *({"schema_version": v, "project": "system-a"} for v in (True, "1", 2, 0)),
        *({"schema_version": 1, "project": p} for p in (False, "system-b", "real", "SYS-DEMO-A", {"origin": "x"})),
        *(
            {"schema_version": 1, "project": "system-a", k: "never-echo"}
            for k in ("grant", "approval", "target", "plan")
        ),
    ],
)
def test_params_are_versioned_exact_and_cannot_supply_authority(params: object) -> None:
    request = json.loads(REQUEST)
    request["params"] = params
    refused(json.dumps(request).encode(), -32602, ErrorCode.INVALID_REQUEST, 7)


@pytest.mark.parametrize(
    "raw",
    [
        REQUEST.replace(b'"method":', b'"method":"plan.execute","method":'),
        REQUEST.replace(b'"project":', rb'"pro\u006aect":"real","project":'),
        REQUEST.replace(b'"project":', b'"plan":[{"payload":{"k":1,"k":2}}],"project":'),
        REQUEST.replace(b'"project":', b'"x":"\\ud800","project":'),
        REQUEST.replace(b'"project":', b'"\\udc00":1,"project":'),
        REQUEST.replace(b'"schema_version":1', b'"schema_version":1.0'),
        REQUEST.replace(b'"id":7', b'"id":1e9999'),
        b" " * (4097 - len(REQUEST)) + REQUEST,
        b"[" * 1500 + b"]" * 1500,
    ],
)
def test_ambiguous_or_out_of_profile_json_is_refused_before_routing(raw: bytes) -> None:
    refused(raw, -32600, ErrorCode.INVALID_REQUEST, None)


@pytest.mark.parametrize(
    "raw",
    [
        b"",
        b"{",
        REQUEST + REQUEST,
        REQUEST.replace(b"system-a", b"\xff"),
        REQUEST.decode().encode("utf-16"),
        b"\xef\xbb\xbf" + REQUEST,
        *(REQUEST.replace(b'"id":7', b'"id":' + n) for n in (b"NaN", b"Infinity", b"-Infinity")),
    ],
)
def test_syntax_errors_have_a_fixed_parse_error(raw: bytes) -> None:
    refused(raw, -32700, ErrorCode.INVALID_REQUEST, None)


@pytest.mark.parametrize("value", [REQUEST.decode(), json.loads(REQUEST), bytearray(REQUEST)])
def test_only_raw_bytes_can_enter_the_boundary(value: object) -> None:
    refused(value, -32600, ErrorCode.INVALID_REQUEST, None)  # type: ignore[arg-type]


def test_frame_at_the_limit_and_largest_exact_id_are_accepted(sim: Simulator) -> None:
    largest_exact_id = 2**53 - 1
    frame = REQUEST.replace(b'"id":7', b'"id":' + str(largest_exact_id).encode())
    response = json.loads(dispatch(frame.ljust(4096), sim))
    assert "result" in response and response["id"] == largest_exact_id


@pytest.mark.parametrize(
    ("method", "kind", "code", "retryable"),
    [
        ("identify", "session_expired", ErrorCode.SESSION_EXPIRED, True),
        ("inventory", "transient", ErrorCode.TRANSIENT, True),
        ("inventory", "interface_changed", ErrorCode.INTERFACE_CHANGED, False),
    ],
)
def test_connector_errors_cross_the_boundary_without_retry(
    sim: Simulator, method: str, kind: str, code: ErrorCode, retryable: bool
) -> None:
    sim.inject(Fault(method, 1, kind))
    response = json.loads(dispatch(REQUEST, sim))
    assert response == {
        "jsonrpc": "2.0",
        "id": 7,
        "error": {"code": -32000, "message": "Read failed", "data": {"code": code, "retryable": retryable}},
    }
    assert not sim.writes


@pytest.mark.parametrize("mismatch", ["identify", "inventory"])
def test_full_fixture_identity_checked_before_read_and_before_release(mismatch: str) -> None:
    identity = synthetic_identity()
    wrong = identity.model_copy(update={"login": "never-echo"})  # same code, different identity
    port = Mock(spec_set=Simulator)
    port.identify.return_value = wrong if mismatch == "identify" else identity
    port.inventory.return_value = generate_system(22)[0].model_copy(update={"system": wrong})
    reply = dispatch(REQUEST, port)
    assert b"never-echo" not in reply
    assert json.loads(reply)["error"]["data"] == {"code": "TARGET_MISMATCH", "retryable": False}
    assert port.inventory.call_count == (0 if mismatch == "identify" else 1)


@pytest.mark.parametrize(
    ("failure", "rpc_code", "code"),
    [
        (HhmError(ErrorCode.NOT_FOUND, "never-echo"), -32000, "NOT_FOUND"),
        (RuntimeError("never-echo"), -32603, "INTERNAL_ERROR"),
    ],
)
def test_exception_text_never_crosses_the_boundary(failure: Exception, rpc_code: int, code: str) -> None:
    port = Mock(spec_set=Simulator)
    port.identify.return_value = synthetic_identity()
    port.inventory.side_effect = failure
    response = json.loads(dispatch(REQUEST, port))
    assert "never-echo" not in json.dumps(response) and "result" not in response
    assert response["error"]["code"] == rpc_code and response["error"]["data"] == {"code": code, "retryable": False}


@pytest.mark.parametrize("field", ["code", "retryable"])
def test_untyped_connector_error_metadata_is_not_reflected(field: str) -> None:
    failure = HhmError(ErrorCode.NOT_FOUND, "never-echo")
    setattr(failure, field, "never-echo")
    port = Mock(spec_set=Simulator)
    port.identify.side_effect = failure
    reply = dispatch(REQUEST, port)
    assert b"never-echo" not in reply
    assert json.loads(reply)["error"]["data"] == {"code": "INTERNAL_ERROR", "retryable": False}


def test_dispatcher_is_not_a_v0_install_input_or_cli_command(capsys: pytest.CaptureFixture[str]) -> None:
    from hermes_homemanager import cli

    root = Path(__file__).resolve().parents[1]
    manifest = runpy.run_path(str(root / "scripts/install_preview.py"))["PACKAGE_FILES"]
    assert not any(path.startswith("broker_contract/") for path in manifest)
    assert cli.main(["inventory.read", "--json"]) == 2
    assert json.loads(capsys.readouterr().out)["error"]["code"] == "INVALID_ARGUMENTS"
