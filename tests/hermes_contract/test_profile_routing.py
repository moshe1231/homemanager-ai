"""Opt-in native client contracts, no network, model, credentials or running gateway.

See docs/CLIENTES-SECUNDARIOS.md. The outer pytest process never imports Hermes.
"""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

if __name__ != "__main__":
    import pytest

    pytestmark = pytest.mark.hermes


def _input(name: str) -> Path:
    if os.environ.get("HHM_SECONDARY_OFFLINE") != "1":
        pytest.skip("opt-in native client contract")
    return Path(os.environ[name]).resolve(strict=True)


def _run(mounts, command, *, settings=None, stdin=""):
    # Each call gets its own empty HOME, pid/net namespaces and /tmp. No host
    # /run, home, keyring, project checkout, env, test answers or inherited FDs.
    args = [
        "/usr/bin/bwrap",
        "--unshare-all",
        "--die-with-parent",
        "--new-session",
        "--cap-drop",
        "ALL",
        "--clearenv",
        "--ro-bind",
        "/usr",
        "/usr",
        "--symlink",
        "usr/bin",
        "/bin",
        "--symlink",
        "usr/lib",
        "/lib",
        "--symlink",
        "usr/lib64",
        "/lib64",
        "--proc",
        "/proc",
        "--dev",
        "/dev",
        "--tmpfs",
        "/tmp",
        "--dir",
        "/tmp/home",
        "--dir",
        "/work",
        "--chdir",
        "/work",
    ]
    for src, dst in mounts:
        args.extend(["--ro-bind", src, dst])
    env = {"HOME": "/tmp/home", "LANG": "C.UTF-8", "PATH": "/usr/bin:/bin", **(settings or {})}
    for key, value in env.items():
        args.extend(["--setenv", key, value])
    run = subprocess.run(
        [*args, "--", *command],
        env={},
        close_fds=True,
        input=stdin,
        text=True,
        capture_output=True,
        timeout=90,
        check=False,
    )
    assert run.returncode == 0, run.stderr[-3000:]
    return run.stdout


def test_claude_project_registration_and_empty_mcp_inventory():
    binary = _input("HHM_SECONDARY_CLAUDE")
    skill = _input("HHM_SECONDARY_SKILL")
    request = "".join(
        json.dumps({"type": "control_request", "request_id": tag, "request": {"subtype": kind}}) + "\n"
        for tag, kind in (("init", "initialize"), ("mcp", "mcp_status"))
    )
    for visible in (True, False):
        mounts = [(binary, "/opt/claude")]
        if visible:
            mounts.append((skill, "/work/.claude/skills/homemanager-ai/SKILL.md"))
        output = _run(
            mounts,
            [
                "/opt/claude",
                "-p",
                "--verbose",
                "--input-format",
                "stream-json",
                "--output-format",
                "stream-json",
                "--no-session-persistence",
                "--setting-sources",
                "project",
                "--tools",
                "",
                "--strict-mcp-config",
                "--mcp-config",
                '{"mcpServers":{}}',
            ],
            settings={
                "CLAUDE_CONFIG_DIR": "/tmp/home/claude",
                "DISABLE_AUTOUPDATER": "1",
                "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
            },
            stdin=request,
        )
        events = [json.loads(line) for line in output.splitlines()]
        assert not any(e["type"] in {"user", "assistant", "result", "stream_event"} for e in events)
        replies = [e["response"] for e in events if e["type"] == "control_response"]
        assert sorted(r["request_id"] for r in replies) == ["init", "mcp"]
        assert all(r["subtype"] == "success" for r in replies)
        by_id = {r["request_id"]: r["response"] for r in replies}
        entries = [c for c in by_id["init"]["commands"] if c["name"] == "homemanager-ai"]
        assert len(entries) == int(visible)
        assert by_id["mcp"]["mcpServers"] == []
        print(f"Claude: skill registrations={len(entries)} MCP servers=0 (control protocol only)")


def _hermes_case(case):
    source = _input("HHM_SECONDARY_ARCHIVE")  # reviewed, source-only archive, not a live installation
    venv = _input("HHM_SECONDARY_VENV")
    python_root = (venv / "bin/python").resolve(strict=True).parents[1]
    mounts = [
        (source, "/opt/hermes"),
        (venv, "/opt/venv"),
        (python_root, python_root),
        (Path(__file__).resolve(), "/opt/contract.py"),
    ]
    output = _run(
        mounts,
        ["/opt/venv/bin/python", "-IB", "/opt/contract.py", case],
        settings={"HERMES_HOME": "/tmp/home/.hermes", "HERMES_DISABLE_LAZY_INSTALLS": "1"},
    )
    rows = [json.loads(line.removeprefix("OBS:")) for line in output.splitlines() if line.startswith("OBS:")]
    assert len(rows) == 1
    print(case, json.dumps(rows[0], sort_keys=True))
    return rows[0]


def test_hermes_hook_in_two_explicit_profile_scopes():
    result = _hermes_case("scopes")
    assert result == {"observations": [[p, p, p] for p in ("default", "secondary", "default")], "restored": True}


def test_hermes_telegram_forward_origin_is_separate_from_sender():
    result = _hermes_case("telegram")
    assert result == [["910000001", None], ["910000001", "910000002"]]


def test_hermes_whatsapp_cloud_forward_flag_is_separate_from_sender():
    result = _hermes_case("cloud")
    assert result == [["910000001", None], ["910000001", True]]


async def _scopes():
    from gateway.config import GatewayConfig, Platform
    from gateway.platforms.event import MessageEvent
    from gateway.run import GatewayRunner
    from gateway.session import SessionSource
    from hermes_cli.plugins import PluginContext, PluginManifest, get_plugin_manager
    from hermes_constants import get_hermes_home

    root = get_hermes_home()
    homes = {root: "default", root / "profiles/secondary": "secondary"}
    for home in homes:
        home.mkdir(parents=True, exist_ok=True)
        (home / "config.yaml").write_text("{}\n")
    runner = object.__new__(GatewayRunner)  # no start(), transports, agent or model
    runner.config = GatewayConfig(multiplex_profiles=True)
    events = {
        label: MessageEvent(
            text="fixture", source=SessionSource(platform=Platform.TELEGRAM, chat_id="fixture", profile=label)
        )
        for label in homes.values()
    }
    seen = []

    def observer(tag):
        def record(*, event, **_):
            seen.append([tag, event.source.profile, homes[get_hermes_home()]])

        return record

    for label, event in events.items():
        with runner._profile_scope_for_source(event.source):
            assert homes[get_hermes_home()] == label
            ctx = PluginContext(PluginManifest(name=f"fixture-{label}"), get_plugin_manager())
            ctx.register_hook("pre_gateway_dispatch", observer(label))
    for label in ("default", "secondary", "default"):
        event = events[label]
        with runner._profile_scope_for_source(event.source):
            assert await runner._hm_pre_gateway_dispatch_hook(event, event.source) is event
    return {"observations": seen, "restored": get_hermes_home() == root}


def _telegram():
    from gateway.config import PlatformConfig
    from gateway.platforms.event import MessageType
    from plugins.platforms.telegram.adapter import TelegramAdapter
    from telegram import Message

    adapter = TelegramAdapter(PlatformConfig())  # no connect()
    sender = {"id": 910000001, "first_name": "Fixture", "is_bot": False}
    origin = {"type": "user", "date": 1, "sender_user": {**sender, "id": 910000002}}
    base = {
        "message_id": 1,
        "from": sender,
        "chat": {"type": "private", "id": sender["id"]},
        "date": 2,
        "text": "fixture",
    }
    rows = []
    for extra in ({}, {"forward_origin": origin}):
        msg = Message.de_json({**base, **extra}, bot=None)
        event = adapter._build_message_event(msg, MessageType.TEXT)
        forwarded = event.raw_message.forward_origin
        rows.append([event.source.user_id, str(forwarded.sender_user.id) if forwarded is not None else None])
    return rows


async def _cloud():
    from gateway.config import PlatformConfig
    from gateway.platforms.whatsapp_cloud import WhatsAppCloudAdapter

    sender = "910000001"
    adapter = WhatsAppCloudAdapter(PlatformConfig(extra={"allow_from": [sender]}))  # no webhook or SDK transport
    rows = []
    for i, context in enumerate(({}, {"forwarded": True})):
        msg = {"from": sender, "id": f"fixture-{i}", "type": "text", "text": {"body": "fixture"}, "context": context}
        event = await adapter._build_message_event_from_cloud(msg, {}, {})
        assert event is not None
        rows.append([event.source.user_id, event.raw_message["context"].get("forwarded")])
    return rows


if __name__ == "__main__":
    if Path(__file__) != Path("/opt/contract.py") or os.environ.get("HERMES_HOME") != "/tmp/home/.hermes":
        raise SystemExit("Run via the isolated pytest wrapper")
    sys.path.insert(0, "/opt/hermes")
    case = sys.argv[1]
    result = _telegram() if case == "telegram" else asyncio.run({"scopes": _scopes, "cloud": _cloud}[case]())
    print("OBS:" + json.dumps(result))
