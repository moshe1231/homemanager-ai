"""Hermes contract tests (BL-104/105/106). Marker ``hermes``; NOT part of scripts/ci.sh.

Runs ``scripts/hermes_contract.sh all`` (throw-away container, no network, read-only Hermes,
temporary HERMES_HOME) and asserts the invariants the architecture relies on, plus the observed
limitations of Hermes 0.21.5 that justify the ADR-0006 revision. A limitation test that starts
failing means Hermes behaviour changed: re-evaluate ADR-0006 before relying on it.

    .venv-314/bin/python -m pytest -m hermes tests/hermes_contract -q
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

pytestmark = [pytest.mark.hermes, pytest.mark.security]
ROOT = Path(__file__).resolve().parents[2]
SYNTH_CODE = "739184"
IDENTITY = {"platform": "hhmfake", "user_id": "910000001", "chat_type": "dm"}


@pytest.fixture(scope="module")
def results() -> dict[str, Any]:
    if shutil.which("docker") is None:
        pytest.skip("docker not available")
    if not Path(os.environ.get("HHM_HERMES_SRC", str(Path.home() / ".hermes/hermes-agent"))).is_dir():
        pytest.skip("no installed Hermes Agent to test against")
    proc = subprocess.run(
        [str(ROOT / "scripts" / "hermes_contract.sh"), "all"], capture_output=True, text=True, timeout=900, check=False
    )
    print(proc.stdout)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    fields = dict(line.split(": ", 1) for line in proc.stdout.splitlines() if ": " in line)
    directory = Path(fields["results_dir"])
    run_id = fields["run_id"]
    assert directory.name == run_id
    spec = importlib.util.spec_from_file_location("result_contract", ROOT / "spikes/hermes_harness/result_contract.py")
    assert spec and spec.loader
    contract = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(contract)
    return contract.load_results(directory, run_id, "all")


# ---- BL-105 / YOLO-01 ------------------------------------------------------------------
def test_yolo01_guard_blocks_under_yolo_env_flag_and_approvals_off(results: dict[str, Any]) -> None:
    s = results["bl105.json"]["yolo_env_and_flag"]
    assert s["markers"] == []
    assert not s["victim_file_created"]
    assert any("decided by the broker" in r for r in s["tool_results"])
    assert any("forbidden command" in r for r in s["tool_results"])


def test_control_allowed_tools_really_execute(results: dict[str, Any]) -> None:
    s = results["bl105.json"]["control_allowed"]
    assert s["victim_file_created"]


def test_guard_callback_raise_and_timeout_fail_closed(results: dict[str, Any]) -> None:
    for name in ("guard_raises", "guard_hangs"):
        assert not results["bl105.json"][name]["victim_file_created"], name


def test_tool_search_bridge_does_not_bypass_the_guard(results: dict[str, Any]) -> None:
    s = results["bl105.json"]["bridge_tool_call"]
    assert s["markers"] == []
    assert s["guard_calls"] == ["hhm_spike_write"]


def test_limitation_malformed_block_directive_is_ignored(results: dict[str, Any]) -> None:
    """A block directive with a non-string message is silently ignored: the tool runs."""
    assert results["bl105.json"]["guard_malformed"]["victim_file_created"]


def test_limitation_agent_terminal_runs_plugin_code_without_any_hook(results: dict[str, Any]) -> None:
    """Same UID: the agent's terminal executes the plugin's write path directly (T-27)."""
    assert "write-executed-via-terminal" in results["bl105.json"]["terminal_imports_plugin"]["markers"]


def test_limitation_pre_tool_call_dispatcher_failure_fails_open(results: dict[str, Any]) -> None:
    d = results["bl105_dispatcher.json"]
    assert not d["normal_dispatch"]["executed"]
    assert d["dispatcher_raises"]["executed"]


# ---- BL-104 identity ---------------------------------------------------------------------
@pytest.mark.parametrize("surface", ["tool", "command", "dispatch_hook"])
def test_bl104_authenticated_identity_at_every_surface(results: dict[str, Any], surface: str) -> None:
    observed = results["bl104_bl106.json"]["bl104_identity"][surface]
    assert observed, surface
    assert all({key: ident[key] for key in IDENTITY} == IDENTITY for ident in observed)


@pytest.mark.parametrize(
    ("case", "user_id", "allowed"),
    [
        ("allowed", "910000001", True),
        ("stranger", "910000666", False),
        ("absent", None, False),
        ("empty", "", False),
        ("invalid", "invalid-synthetic-identity", False),
    ],
)
def test_bl104_reaches_actual_gateway_authorization(
    results: dict[str, Any], case: str, user_id: str | None, allowed: bool
) -> None:
    s = results["bl104_bl106.json"]["bl104_authorization"][case]
    assert s["injected_user_id"] == user_id
    # BasePlatformAdapter.build_source normalizes an empty sender to None. Preserve the
    # exact injected value above, and require that the normalized source is still denied.
    expected_identity = {**IDENTITY, "user_id": None if user_id == "" else user_id}
    assert len(s["dispatch_hook_calls"]) == 1
    assert s["dispatch_hook_calls"][0]["approve"] is False  # benign message: hook must not skip
    assert {key: s["dispatch_hook_calls"][0]["identity"][key] for key in IDENTITY} == expected_identity
    assert s["authorization_calls"] == [
        {
            "point": "GatewayRunner._is_user_authorized_for_source",
            "identity": expected_identity,
            "allowed": allowed,
        }
    ]
    assert len(s["identity_command_calls"]) == int(allowed)
    if allowed:
        assert {key: s["identity_command_calls"][0]["identity"][key] for key in IDENTITY} == IDENTITY
    assert s["model_requests"] == 0
    assert s["whoami_tool_calls"] == []
    assert s["approve_command_calls"] == []


def test_bl113_remains_explicitly_unqualified(results: dict[str, Any]) -> None:
    assert results["bl104_bl106.json"]["bl113"] == {
        "multiplex_profiles": "unqualified",
        "forwarded_messages": "unqualified",
    }


# ---- BL-106: four session states -----------------------------------------------------------
def test_bl106_idle_interception_keeps_code_from_model(results: dict[str, Any]) -> None:
    s = results["bl104_bl106.json"]["bl106_idle"]
    assert s["code_in_model_requests"] == 0
    assert [c["approve"] for c in s["dispatch_hook_calls"]] == [True]


@pytest.mark.parametrize("mode", ["interrupt", "queue", "steer"])
def test_bl106_busy_states_deliver_the_code_to_the_model(results: dict[str, Any], mode: str) -> None:
    """Confirmed limitation: with the agent busy the hook is not called and the code reaches the model."""
    s = results["bl104_bl106.json"][f"bl106_{mode}"]
    assert s["code_in_model_requests"] >= 1
    assert not any(c["approve"] for c in s["dispatch_hook_calls"])
    assert s["approve_command_calls"] == []


def test_bl106_hook_exception_is_not_skip(results: dict[str, Any]) -> None:
    """An exception in pre_gateway_dispatch does not drop the message (fail-open); in the idle state the
    plugin command catches it, so here the code still stays out of the model."""
    s = results["bl104_bl106.json"]["bl106_hook_raises_idle"]
    assert len(s["approve_command_calls"]) == 1
    assert s["code_in_model_requests"] == 0


def test_bl106_code_persists_in_state_db_and_debug_logs(results: dict[str, Any]) -> None:
    loc = results["bl104_bl106.json"]["code_locations_under_hermes_home"]
    assert "state.db" in loc["files"]


def test_results_files_never_contain_the_synthetic_code(results: dict[str, Any]) -> None:
    for name in ("bl105.json", "bl105_dispatcher.json", "bl104_bl106.json"):
        assert SYNTH_CODE not in json.dumps(results[name])
