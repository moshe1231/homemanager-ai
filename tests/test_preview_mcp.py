"""Wire tests of the optional local MCP transport (no Codex credentials)."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SERVER = ROOT / "scripts/homemanager_mcp.py"


@pytest.fixture(scope="module")
def cli(tmp_path_factory):
    # Test launcher for this checkout; the separate Codex trial uses the installed release.
    entry = tmp_path_factory.mktemp("mcp-test") / "homemanager-ai"
    entry.write_text(
        f"#!{sys.executable}\nimport sys\nsys.path.insert(0,{str(ROOT / 'src')!r})\n"
        "from hermes_homemanager.cli import main\nsys.exit(main())\n"
    )
    entry.chmod(0o700)
    return entry


def exchange(requests, cli=Path("/nonexistent"), skill=ROOT / "skills/homemanager-ai/SKILL.md"):
    assert SERVER.exists(), "missing optional stdio facade"
    calls = [
        (
            "initialize",
            {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}},
        ),
        ("notifications/initialized", {}),
        *requests,
    ]
    messages = [
        dict(jsonrpc="2.0", method=m, params=p, **({} if m.startswith("notifications/") else {"id": i}))
        for i, (m, p) in enumerate(calls)
    ]
    run = subprocess.run(
        [sys.executable, "-IB", SERVER, "--cli", cli, "--skill", skill],
        input=b"".join(json.dumps(x).encode() + b"\n" for x in messages),
        capture_output=True,
        check=True,
        timeout=30,
    )
    replies = [json.loads(line) for line in run.stdout.splitlines()]
    return replies[1:], [json.loads(line) for line in run.stderr.splitlines()]


def call(name, args=None):
    return "tools/call", {"name": name, "arguments": {} if args is None else args}


def test_discovery_is_closed():
    (reply,), audit = exchange([("tools/list", {})])
    tools = reply["result"]["tools"]
    assert {t["name"] for t in tools} == {
        "skill",
        "help",
        "doctor",
        "inventory",
        "analyze",
        "plan",
        "hash",
        "diff",
        "report",
        "validate",
        "export",
    }
    assert all(t["inputSchema"]["additionalProperties"] is False for t in tools)
    assert not audit


@pytest.mark.parametrize(
    "verb", ["doctor", "inventory", "analyze", "plan", "hash", "diff", "report", "export", "validate"]
)
def test_exact_cli_stdout(verb, cli):
    (reply,), audit = exchange([call(verb)], cli)
    output = reply["result"]["content"][0]["text"].encode()
    assert output == subprocess.check_output([cli, verb, "--project", "system-a", "--json"])
    assert audit[0]["exit"] == 0


def test_pipe_revalidates_export_and_reads_installed_skill(cli):
    (skill, result), audit = exchange([call("skill"), call("validate", {"replay": True})], cli)
    assert skill["result"]["content"][0]["text"] == (ROOT / "skills/homemanager-ai/SKILL.md").read_text()
    assert json.loads(result["result"]["content"][0]["text"])["valid"] is True
    assert [a["verb"] for a in audit] == ["export", "validate"]
    assert audit[0]["stdout_sha256"] == audit[1]["stdin_sha256"]


@pytest.mark.parametrize(
    ("verb", "args"),
    [
        ("apply", {}),
        ("doctor", {"url": "x"}),
        ("inventory", {"project": "real"}),
        ("validate", {"replay": 1}),
        ("plan", {"intent": {"bindings": [], "target": {}}}),
    ],
)
def test_refuses_before_spawn(verb, args):
    (r,), audit = exchange([call(verb, args)])
    assert "error" in r or r["result"]["isError"]
    assert not audit


def test_intent_replay_and_domain_error_are_not_fabricated(cli):
    action = {"device_id": "dev-a0108", "action_code": "OPEN", "environment_id": "env-00"}
    binding = {"keypad_id": "KP-SALA-1", "button": 4, "event": "click", "actions": [action]}
    (good, bad), audit = exchange(
        [
            call("validate", {"bindings": [binding], "replay": True}),
            call("plan", {"bindings": [{**binding, "keypad_id": "unknown"}]}),
        ],
        cli,
    )
    assert json.loads(good["result"]["content"][0]["text"])["valid"]
    assert [a["verb"] for a in audit] == ["inventory", "export", "validate", "inventory", "plan"]
    assert audit[1]["stdout_sha256"] == audit[2]["stdin_sha256"]
    assert audit[-1]["exit"] == bad["result"]["_meta"]["homemanager-ai/exitCode"] == 2
    assert bad["result"]["isError"]
    assert json.loads(bad["result"]["content"][0]["text"])["error"]["code"] == "UNRESOLVED_POSITION"


@pytest.mark.parametrize("frame", [b'{"jsonrpc":"2.0","id":1,"id":2,"method":"tools/list"}\n', b"a" * (256 * 1024 + 1)])
def test_duplicate_or_oversize_frame_cannot_spawn(frame):
    result = subprocess.run(
        [sys.executable, "-IB", SERVER, "--cli", "/absent", "--skill", "/absent"],
        input=frame,
        capture_output=True,
        timeout=3,
        check=False,
    )
    assert not result.stderr
    if result.returncode:
        assert result.returncode == 2 and not result.stdout
    else:
        assert "error" in json.loads(result.stdout)
