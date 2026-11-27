"""Synthetic-only unit tests for the contract harness; no installed Hermes imports."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
HARNESS = ROOT / "spikes/hermes_harness"


def load_module(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_identity_command_passes_hook_without_exception_or_skip(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    plugin = load_module("spike_plugin", HARNESS / "plugin/hhm-spike/__init__.py")
    monkeypatch.setenv("HHM_SPIKE_OUT", str(tmp_path))
    identity = {"platform": "hhmfake", "user_id": "910000001", "chat_type": "dm"}
    monkeypatch.setattr(plugin, "_session_identity", lambda: identity)
    commands = {}
    ctx = SimpleNamespace(
        register_hook=lambda *a, **kw: None,
        register_tool=lambda *a, **kw: None,
        register_command=lambda name, handler, **kw: commands.update({name: handler}),
    )
    plugin.register(ctx)
    assert "hm-whoami" in commands
    event = SimpleNamespace(
        text="/hm-whoami",
        source=SimpleNamespace(platform=SimpleNamespace(value="hhmfake"), user_id="910000001", chat_type="dm"),
    )
    assert plugin._pre_gateway_dispatch(event=event) is None
    commands["hm-whoami"]("")
    records = [json.loads(line) for line in (tmp_path / "records.jsonl").read_text().splitlines()]
    assert records[-1]["kind"] == "identity_command"
    assert records[-1]["identity"] == identity
    assert records[0]["approve"] is False


def test_authorization_observer_records_real_verdict_without_changing_it() -> None:
    probes = load_module("gateway_probes", HARNESS / "gateway_probes.py")
    actual_calls = []

    def actual(source: Any) -> bool:
        actual_calls.append(source.user_id)
        return source.user_id == "910000001"

    runner = SimpleNamespace(_is_user_authorized_for_source=actual)
    calls = probes.observe_authorization(runner)
    for user, expected in (("910000001", True), ("910000666", False), (None, False), ("", False)):
        source = SimpleNamespace(platform=SimpleNamespace(value="hhmfake"), user_id=user, chat_type="dm")
        assert runner._is_user_authorized_for_source(source) is expected
    assert actual_calls == ["910000001", "910000666", None, ""]
    assert [call["allowed"] for call in calls] == [True, False, False, False]
    assert all(call["point"] == "GatewayRunner._is_user_authorized_for_source" for call in calls)
    assert calls[0]["identity"] == {"platform": "hhmfake", "user_id": "910000001", "chat_type": "dm"}


def test_saved_results_carry_producer_run_identity(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    common = load_module("spike_common", HARNESS / "common.py")
    monkeypatch.setattr(common, "OUT", tmp_path)
    monkeypatch.setenv("HHM_RUN_ID", "run.synthetic")
    monkeypatch.setenv("HHM_TARGET", "all")
    common.save("bl105.json", {"synthetic": True})
    doc = json.loads((tmp_path / "bl105.json").read_text())
    assert doc["_provenance"] == {"run_id": "run.synthetic", "target": "all", "artifact": "bl105.json"}


def test_loader_rejects_cross_run_and_modified_artifacts(tmp_path: Path) -> None:
    contract = load_module("result_contract", HARNESS / "result_contract.py")
    name = "bl104_bl106.json"
    doc = {"_provenance": {"run_id": "run.synthetic", "target": "bl104", "artifact": name}}
    (tmp_path / name).write_text(json.dumps(doc))
    contract.finalize(tmp_path, "run.synthetic", "bl104")
    assert contract.load_results(tmp_path, "run.synthetic", "bl104")[name] == doc
    with pytest.raises(ValueError, match="manifest"):
        contract.load_results(tmp_path, "run.other", "bl104")
    (tmp_path / name).write_text(json.dumps({**doc, "changed": True}))
    with pytest.raises(ValueError, match="manifest"):
        contract.load_results(tmp_path, "run.synthetic", "bl104")
