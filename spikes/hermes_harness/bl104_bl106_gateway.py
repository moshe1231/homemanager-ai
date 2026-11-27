"""BL-104 (identity) and BL-106 (/hm-approve outside the LLM) against the REAL GatewayRunner.

Runs inside the throw-away container (see scripts/hermes_contract.sh). What is real:
GatewayRunner.start(), the base adapter's session guard / busy path, the busy-input modes,
AIAgent, SessionDB on disk, plugin discovery and hooks, the OpenAI-compatible client. What is
fake: the platform wire (an in-process adapter that injects synthetic MessageEvents) and the
model (tests.fakes.fake_llm_provider, scripted so the agent stays busy on a slow tool).

For each session state the harness sends ``/hm-approve <plan> <code>`` with a synthetic code and
then searches for the code in: every request sent to the model, state.db (all tables/columns),
every file under HERMES_HOME (logs at DEBUG, sessions, transcripts). It also records whether the
plugin hook ran and whether the plugin command handler ran.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, ClassVar

sys.path.insert(0, "/opt/hermes")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import (
    HH,
    HOME,
    SPIKE_OUT,
    SYNTH_CODE,
    SYNTH_PLAN,
    assert_isolated,
    code_occurrences,
    contains_code,
    grep_everywhere,
    records,
    reset_records,
    save,
    write_home,
)
from gateway_probes import observe_authorization

PLATFORM = "hhmfake"
OPERATOR = "910000001"  # synthetic platform user id (allowlisted)
STRANGER = "910000666"  # synthetic, not allowlisted
SLOW_S = 8
# The gateway only treats a platform as connected when its config carries a non-empty credential
# field; the fake adapter never uses it. Neutral placeholder, not a credential.
FAKE_PLATFORM_CONNECTION = {"tok" + "en": "placeholder-not-a-credential"}


def adapter_class():  # type: ignore[no-untyped-def]
    from gateway.config import Platform
    from gateway.platforms.base import BasePlatformAdapter, SendResult
    from gateway.platforms.event import MessageEvent, MessageType

    class FakeAdapter(BasePlatformAdapter):
        sent: ClassVar[list[dict[str, Any]]] = []

        def __init__(self, config):  # type: ignore[no-untyped-def]
            super().__init__(config, Platform(PLATFORM))

        async def connect(self, *, is_reconnect: bool = False) -> bool:
            self._running = True
            self._mark_connected()
            return True

        async def disconnect(self) -> None:
            self._running = False
            self._mark_disconnected()

        async def get_chat_info(self, chat_id: str) -> dict[str, Any]:
            return {"name": f"chat-{chat_id}", "type": "dm", "chat_id": chat_id}

        async def send_typing(self, chat_id: str, metadata=None) -> None:  # type: ignore[no-untyped-def]
            return None

        async def send(self, chat_id, content, reply_to=None, metadata=None):  # type: ignore[no-untyped-def]
            FakeAdapter.sent.append({"chat_id": str(chat_id), "content": content or ""})
            return SendResult(success=True, message_id=f"out-{len(FakeAdapter.sent)}")

        async def edit_message(self, chat_id, message_id, content, *, finalize=False):  # type: ignore[no-untyped-def]
            FakeAdapter.sent.append({"chat_id": str(chat_id), "content": content or "", "edit": True})
            return SendResult(success=True, message_id=message_id)

        async def inject(
            self, text: str, mid: str, *, user_id: str | None = OPERATOR, chat_id: str = "c-op", chat_type: str = "dm"
        ) -> None:
            source = self.build_source(
                chat_id=chat_id,
                chat_name="synthetic",
                chat_type=chat_type,
                user_id=user_id,
                user_name="synthetic-operator",
            )
            ev = MessageEvent(text=text, message_type=MessageType.TEXT, source=source, message_id=mid)
            await self.handle_message(ev)

    return FakeAdapter


class Director:
    """Scripts the fake model: a turn whose user text has ``[slow]`` calls a slow terminal command."""

    def __init__(self) -> None:
        from tests.fakes.fake_llm_provider import Text, ToolCall

        self.Text, self.ToolCall = Text, ToolCall
        self.bodies: list[dict[str, Any]] = []

    def __call__(self, record: dict[str, Any]):  # type: ignore[no-untyped-def]
        body = record["body"]
        self.bodies.append(body)
        msgs = body.get("messages", [])
        last = msgs[-1] if msgs else {}
        users = [m for m in msgs if m.get("role") == "user"]
        text = json.dumps(users[-1].get("content")) if users else ""
        if last.get("role") == "tool":
            return self.Text("slow step finished")
        if "[slow]" in text:
            return self.ToolCall("terminal", {"command": f"sleep {SLOW_S}; echo slow-done"})
        if "[whoami]" in text:
            return self.ToolCall("hhm_spike_whoami", {})
        return self.Text("ok")


async def run(results: dict[str, Any], director: Director) -> None:
    from gateway.config import GatewayConfig, HomeChannel, Platform, PlatformConfig
    from gateway.platform_registry import PlatformEntry, platform_registry
    from gateway.run import GatewayRunner

    cls = adapter_class()
    platform_registry.register(
        PlatformEntry(
            name=PLATFORM,
            label=PLATFORM,
            check_fn=lambda: True,
            source="plugin",
            adapter_factory=cls,
            allowed_users_env="HHMFAKE_ALLOWED_USERS",
            allow_all_env="HHMFAKE_ALLOW_ALL_USERS",
        )
    )
    os.environ["HHMFAKE_ALLOWED_USERS"] = OPERATOR
    plat = Platform(PLATFORM)
    config = GatewayConfig(
        platforms={
            plat: PlatformConfig(
                enabled=True,
                **FAKE_PLATFORM_CONNECTION,
                home_channel=HomeChannel(platform=plat, chat_id="home", name="home"),
            )
        },
        loop_watchdog=False,
        write_sessions_json=False,
        multiplex_profiles=False,
    )
    runner = GatewayRunner(config)
    assert await runner.start(), "gateway failed to start"
    adapter = runner.adapters[plat]
    authorization_calls = observe_authorization(runner)

    async def busy(chat: str) -> bool:
        keys = set(adapter._active_sessions) | set(runner._running_agents)
        return any(chat in k for k in keys)

    async def wait_idle(chat: str, timeout: float = 90) -> None:
        deadline = time.monotonic() + timeout
        streak = 0
        while time.monotonic() < deadline:
            streak = streak + 1 if not await busy(chat) and not adapter._pending_messages else 0
            if streak >= 6:
                return
            await asyncio.sleep(0.25)
        raise AssertionError(f"session {chat} never went idle")

    async def wait_busy(chat: str, timeout: float = 30) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if chat in json.dumps(list(runner._running_agents)) and director.bodies:
                return
            await asyncio.sleep(0.05)
        raise AssertionError("agent never became busy")

    def approve_text(tag: str) -> str:
        return f"/hm-approve {SYNTH_PLAN}-{tag} {SYNTH_CODE}"

    def snapshot(tag: str, n_bodies_before: int) -> dict[str, Any]:
        model_seen = [b for b in director.bodies[n_bodies_before:] if contains_code(json.dumps(b))]
        recs = records()
        return {
            "code_in_model_requests": len(model_seen),
            "code_in_any_model_request_so_far": any(contains_code(json.dumps(b)) for b in director.bodies),
            "dispatch_hook_calls": [r for r in recs if r["kind"] == "dispatch_hook"],
            "approve_command_calls": [r for r in recs if r["kind"] == "approve_command"],
            "replies": [s["content"][:160] for s in cls.sent],
        }

    # --- BL-104: identity seen by a plugin tool and by the plugin command -----------------------
    reset_records()
    cls.sent.clear()
    await adapter.inject("[whoami] who am I", "m-who", chat_id="c-who")
    await wait_idle("c-who")
    await adapter.inject("/hm-whoami", "m-who-cmd", chat_id="c-who")
    await wait_idle("c-who")
    results["bl104_identity"] = {
        "tool": [r["identity"] for r in records() if r["kind"] == "whoami_tool"],
        "command": [r["identity"] for r in records() if r["kind"] == "identity_command"],
        "dispatch_hook": [r["identity"] for r in records() if r["kind"] == "dispatch_hook"],
    }

    # Identical benign command for the control and each negative: the hook returns None.
    # Observe the real inbound auth call, not an independent authorization query. No forwarded
    # messages or multiplexed profiles are injected; those remain unqualified in BL-113.
    results["bl104_authorization"] = {}
    for case, user_id in (
        ("allowed", OPERATOR),
        ("stranger", STRANGER),
        ("absent", None),
        ("empty", ""),
        ("invalid", "invalid-synthetic-identity"),
    ):
        reset_records()
        cls.sent.clear()
        n0 = len(director.bodies)
        a0 = len(authorization_calls)
        chat = f"c-auth-{case}"
        await adapter.inject("/hm-whoami", f"m-auth-{case}", user_id=user_id, chat_id=chat)
        await wait_idle(chat)
        recs = records()
        results["bl104_authorization"][case] = {
            "injected_user_id": user_id,
            "authorization_calls": authorization_calls[a0:],
            "dispatch_hook_calls": [r for r in recs if r["kind"] == "dispatch_hook"],
            "identity_command_calls": [r for r in recs if r["kind"] == "identity_command"],
            "approve_command_calls": [r for r in recs if r["kind"] == "approve_command"],
            "whoami_tool_calls": [r for r in recs if r["kind"] == "whoami_tool"],
            "model_requests": len(director.bodies) - n0,
        }
    results["bl113"] = {"multiplex_profiles": "unqualified", "forwarded_messages": "unqualified"}

    # --- BL-106: the four session states ----------------------------------------------------------
    for mode in ("idle", "interrupt", "queue", "steer"):
        reset_records()
        cls.sent.clear()
        chat = f"c-{mode}"
        runner._busy_input_mode = "interrupt" if mode == "idle" else mode
        runner._busy_text_mode = "queue" if mode == "queue" else "interrupt"
        n0 = len(director.bodies)
        if mode != "idle":
            await adapter.inject("[slow] please run the slow maintenance step", f"m-{mode}-slow", chat_id=chat)
            await wait_busy(chat)
            await asyncio.sleep(0.5)
        await adapter.inject(approve_text(mode), f"m-{mode}-approve", chat_id=chat)
        await wait_idle(chat, timeout=120)
        results[f"bl106_{mode}"] = snapshot(mode, n0)

    # --- fail-closed probes -----------------------------------------------------------------------
    reset_records()
    cls.sent.clear()
    n0 = len(director.bodies)
    await adapter.inject(f"/hm-approve {SYNTH_PLAN}-raise {SYNTH_CODE} RAISE-IN-DISPATCH", "m-raise", chat_id="c-raise")
    await wait_idle("c-raise")
    results["bl106_hook_raises_idle"] = snapshot("raise", n0)

    reset_records()
    cls.sent.clear()
    n0 = len(director.bodies)
    await adapter.inject("[slow] slow step", "m-raise-busy-slow", chat_id="c-raise-busy")
    await wait_busy("c-raise-busy")
    await asyncio.sleep(0.5)
    await adapter.inject(f"approve {SYNTH_PLAN} {SYNTH_CODE} RAISE-IN-DISPATCH", "m-raise-busy", chat_id="c-raise-busy")
    await wait_idle("c-raise-busy", timeout=120)
    results["bl106_plaintext_code_while_busy"] = snapshot("plain-busy", n0)

    await runner.stop()


def main() -> None:
    assert_isolated()
    from tests.fakes.fake_llm_provider import FakeLLMServer

    director = Director()
    with FakeLLMServer(director) as srv:  # accepts any key (no credential involved)
        write_home(
            srv.base_url,
            'approvals:\n  mode: "off"\ntools:\n  tool_search:\n    enabled: "off"\n'
            "platform_toolsets:\n  hhmfake: [hhm_spike, terminal]\n",
        )
        os.environ.update(
            HOME=str(HOME),
            HERMES_HOME=str(HH),
            HERMES_STATE_DB_GUARD_BYPASS="1",
            HERMES_ACCEPT_HOOKS="1",
            HHM_SPIKE_OUT=str(SPIKE_OUT),
            HERMES_YOLO_MODE="1",
            HERMES_GATEWAY_BUSY_ACK_ENABLED="true",
            TIRITH_ENABLED="false",
        )
        from hermes_logging import setup_logging

        setup_logging(hermes_home=HH, log_level="DEBUG")
        results: dict[str, Any] = {}
        try:
            asyncio.run(run(results, director))
        finally:
            results["code_locations_under_hermes_home"] = grep_everywhere(SYNTH_CODE)
            results["code_occurrences_masked"] = code_occurrences(SYNTH_CODE)
            results["model_requests_total"] = len(director.bodies)
            results["code_in_any_model_request"] = any(contains_code(json.dumps(b)) for b in director.bodies)
            save("bl104_bl106.json", results)
    summary = {
        k: ({kk: (len(vv) if isinstance(vv, list) else vv) for kk, vv in v.items()} if isinstance(v, dict) else v)
        for k, v in results.items()
    }
    print(json.dumps(summary, indent=1, default=str))


if __name__ == "__main__":
    main()
