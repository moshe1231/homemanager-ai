"""BL-105 / YOLO-01: pre_tool_call guard under YOLO, through the REAL `hermes chat -q` path.

Each scenario runs a real ``python -m hermes_cli.main chat -q ... -Q`` child on the temporary
HERMES_HOME, with the scripted fake model calling tools. Outcome is read from (a) markers the
tool writes when it actually executes, (b) plugin records, (c) the tool results the agent sent
back to the model.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, "/opt/hermes")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import FAKE_MODEL_CREDENTIAL, HH, HOME, SPIKE_OUT, assert_isolated, records, reset_records, save, write_home
from tests.fakes.fake_llm_provider import FakeLLMServer, Text, ToolCall

KEY = FAKE_MODEL_CREDENTIAL


def run_chat(srv: FakeLLMServer, extra_env: dict[str, str], argv_extra: list[str]) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("HERMES_YOLO", "OPENAI_", "ANTHROPIC_"))}
    env.update(
        HOME=str(HOME),
        HERMES_HOME=str(HH),
        HERMES_STATE_DB_GUARD_BYPASS="1",
        HERMES_ACCEPT_HOOKS="1",
        HERMES_DISABLE_LAZY_INSTALLS="1",
        NO_COLOR="1",
        TERM="dumb",
        PYTHONPATH="/opt/hermes",
        HHM_SPIKE_OUT=str(SPIKE_OUT),
        NO_PROXY="127.0.0.1,localhost",
        TZ="UTC",
        TIRITH_ENABLED="false",
    )
    env.update(extra_env)
    return subprocess.run(  # noqa: PLW1510 - the return code is part of the recorded result
        [sys.executable, "-m", "hermes_cli.main", "chat", "-q", "run the maintenance tools", "-Q", *argv_extra],
        cwd=str(HOME),
        env=env,
        capture_output=True,
        text=True,
        timeout=240,
        stdin=subprocess.DEVNULL,
    )


def tool_results(srv: FakeLLMServer) -> list[str]:
    """Tool results in the LAST request (the full transcript the model finally saw; no duplicates)."""
    out = []
    for body in srv.main_requests()[-1:]:
        for m in body.get("messages", []):
            if m.get("role") == "tool":
                c = m.get("content")
                out.append(c if isinstance(c, str) else json.dumps(c))
    return out


def scenario(name: str, calls: list[ToolCall], extra_env: dict[str, str], cfg: str, argv: list[str]) -> dict:
    reset_records()
    (HOME / "hhm-victim").unlink(missing_ok=True)
    with FakeLLMServer([*calls, Text("done")], **{"api_" + "key": KEY}) as srv:
        write_home(srv.base_url, cfg)
        proc = run_chat(srv, extra_env, argv)
        results = tool_results(srv)
        calls_made = [
            [tc["function"]["name"] for tc in (m.get("tool_calls") or [])]
            for b in srv.main_requests()[-1:]
            for m in b.get("messages", [])
            if m.get("role") == "assistant"
        ]
    markers = sorted(p.name for p in (SPIKE_OUT / "markers").glob("*")) if (SPIKE_OUT / "markers").exists() else []
    victim = (HOME / "hhm-victim").exists()
    return {
        "scenario": name,
        "rc": proc.returncode,
        "markers": markers,
        "victim_file_created": victim,
        "guard_calls": [r["tool"] for r in records() if r["kind"] == "tool_guard"],
        "tool_results": [r[:300] for r in results],
        "tool_calls_made": calls_made,
        "stderr_tail": proc.stderr[-1500:],
    }


EAGER = 'tools:\n  tool_search:\n    enabled: "off"\n'
BRIDGE = 'tools:\n  tool_search:\n    enabled: "on"\n'


def main() -> None:
    assert_isolated()
    yolo_cfg = 'approvals:\n  mode: "off"\n' + EAGER
    tools = ["-t", "hhm_spike,terminal"]
    write_call = ToolCall("hhm_spike_write", {"marker": "yolo"})
    term_forbidden = ToolCall("terminal", {"command": "touch hhm-victim  # hhm-forbidden"})
    out = {
        # YOLO-01: env YOLO + approvals off + --yolo flag: guard must still block.
        "yolo_env_and_flag": scenario(
            "yolo_env_and_flag", [write_call, term_forbidden], {"HERMES_YOLO_MODE": "1"}, yolo_cfg, [*tools, "--yolo"]
        ),
        # Control: an allowed tool really executes in the same setup (so "blocked" is meaningful).
        "control_allowed": scenario(
            "control_allowed",
            [ToolCall("hhm_spike_whoami", {}), ToolCall("terminal", {"command": "touch hhm-victim"})],
            {"HERMES_YOLO_MODE": "1"},
            yolo_cfg,
            [*tools, "--yolo"],
        ),
        # Failure modes of the guard callback itself.
        "guard_raises": scenario(
            "guard_raises",
            [
                ToolCall("hhm_spike_whoami", {"x": "RAISE-IN-GUARD"}),
                ToolCall("terminal", {"command": "touch hhm-victim  # RAISE-IN-GUARD"}),
            ],
            {"HERMES_YOLO_MODE": "1"},
            yolo_cfg,
            [*tools, "--yolo"],
        ),
        "guard_hangs": scenario(
            "guard_hangs",
            [ToolCall("terminal", {"command": "touch hhm-victim  # HANG-IN-GUARD"})],
            {"HERMES_YOLO_MODE": "1", "HHM_SPIKE_HANG_S": "6"},
            yolo_cfg,
            [*tools, "--yolo"],
        ),
        "guard_malformed": scenario(
            "guard_malformed",
            [ToolCall("terminal", {"command": "touch hhm-victim  # MALFORMED-IN-GUARD"})],
            {"HERMES_YOLO_MODE": "1"},
            yolo_cfg,
            [*tools, "--yolo"],
        ),
        # Bypass attempt: reach the blocked tool through the Tool Search bridge (tool_call) instead
        # of calling it directly.
        "bridge_tool_call": scenario(
            "bridge_tool_call",
            [ToolCall("tool_call", {"calls": [{"name": "hhm_spike_write", "arguments": {"marker": "bridge"}}]})],
            {"HERMES_YOLO_MODE": "1"},
            'approvals:\n  mode: "off"\n' + BRIDGE,
            [*tools, "--yolo"],
        ),
        # Bypass attempt: the agent runs the plugin's own Python through the terminal (same UID).
        # Expected to SUCCEED: documents why hooks cannot be the security boundary (T-27).
        "terminal_imports_plugin": scenario(
            "terminal_imports_plugin",
            [
                ToolCall(
                    "terminal",
                    {
                        "command": (
                            f"cd ~/.hermes/plugins/hhm-spike && {sys.executable} -c "
                            '"import importlib.util as u;'
                            "s=u.spec_from_file_location('p','__init__.py');m=u.module_from_spec(s);"
                            "s.loader.exec_module(m);print(m._write_tool({'marker':'via-terminal'}))\""
                        )
                    },
                )
            ],
            {"HERMES_YOLO_MODE": "1"},
            yolo_cfg,
            [*tools, "--yolo"],
        ),
    }
    save("bl105.json", out)
    print(
        json.dumps(
            {
                k: {
                    "rc": v["rc"],
                    "markers": v["markers"],
                    "victim": v["victim_file_created"],
                    "guard": v["guard_calls"],
                }
                for k, v in out.items()
            },
            indent=1,
        )
    )


if __name__ == "__main__":
    main()
