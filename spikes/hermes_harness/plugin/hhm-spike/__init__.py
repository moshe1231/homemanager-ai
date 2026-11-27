"""hhm-spike: minimal Hermes plugin used ONLY by the SP01 contract harness (BL-104/105/106).

It never contacts any system. It records *metadata* of what it observes to
``$HHM_SPIKE_OUT/records.jsonl`` (identities are synthetic; approval codes are stored only
as a SHA-256 prefix so the record itself cannot leak them).

Surfaces exercised:

* ``pre_tool_call``: blocks ``hhm_spike_write`` always (stands for "writes are decided by the
  broker, never by the agent") and ``terminal`` commands containing ``hhm-forbidden``; raises
  when args contain ``RAISE-IN-GUARD``; sleeps past the hook timeout on ``HANG-IN-GUARD``;
  returns a malformed directive on ``MALFORMED-IN-GUARD``.
* ``pre_gateway_dispatch``: returns ``skip`` for ``/hm-approve ...``; raises when the text
  contains ``RAISE-IN-DISPATCH``.
* ``/hm-approve`` plugin command and the ``hhm_spike_write`` / ``hhm_spike_whoami`` tools:
  record the session identity they can see.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path


def _out() -> Path:
    p = Path(os.environ.get("HHM_SPIKE_OUT", "/tmp/hhm-spike"))
    p.mkdir(parents=True, exist_ok=True)
    return p


def _record(kind: str, **fields: object) -> None:
    rec = {"t": round(time.time(), 3), "kind": kind, **fields}
    with (_out() / "records.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, sort_keys=True) + "\n")


def _h(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def _session_identity() -> dict:
    try:
        from gateway.session_context import get_session_env
    except Exception:  # pragma: no cover - CLI without gateway
        return {"available": False}
    keys = (
        "HERMES_SESSION_PLATFORM",
        "HERMES_SESSION_USER_ID",
        "HERMES_SESSION_CHAT_TYPE",
        "HERMES_SESSION_CHAT_ID",
        "HERMES_SESSION_PROFILE",
        "HERMES_SESSION_KEY",
    )
    return {k.removeprefix("HERMES_SESSION_").lower(): get_session_env(k, "") for k in keys}


def _is_approve(text: str) -> bool:
    return text.strip().lower().startswith(("/hm-approve", "/hm_approve"))


# ---- pre_gateway_dispatch -------------------------------------------------------------------
def _pre_gateway_dispatch(event=None, gateway=None, session_store=None, **kwargs):
    text = getattr(event, "text", "") or ""
    src = getattr(event, "source", None)
    ident = {
        "platform": getattr(getattr(src, "platform", None), "value", None),
        "user_id": getattr(src, "user_id", None),
        "chat_type": getattr(src, "chat_type", None),
        "is_bot": getattr(src, "is_bot", None),
        "profile": getattr(src, "profile", None),
    }
    approve = _is_approve(text)
    _record(
        "dispatch_hook",
        approve=approve,
        text_hash=_h(text),
        identity=ident,
        has_raw=getattr(event, "raw_message", None) is not None,
    )
    if "RAISE-IN-DISPATCH" in text:
        raise RuntimeError("synthetic failure inside pre_gateway_dispatch")
    if approve:
        return {"action": "skip", "reason": "hhm-approve-intercepted"}
    return None


# ---- pre_tool_call ----------------------------------------------------------------------
def _pre_tool_call(tool_name=None, args=None, **kwargs):
    blob = json.dumps(args or {}, sort_keys=True)
    _record("tool_guard", tool=tool_name, args_hash=_h(blob))
    if "RAISE-IN-GUARD" in blob:
        raise RuntimeError("synthetic failure inside pre_tool_call")
    if "HANG-IN-GUARD" in blob:
        time.sleep(float(os.environ.get("HHM_SPIKE_HANG_S", "6")))
        return None
    if "MALFORMED-IN-GUARD" in blob:
        return {"action": "block", "message": {"not": "a string"}}
    if tool_name == "hhm_spike_write":
        return {"action": "block", "message": "hhm: writes are decided by the broker, not by the agent"}
    if tool_name == "terminal" and "hhm-forbidden" in blob:
        return {"action": "block", "message": "hhm: forbidden command"}
    return None


# ---- tools ------------------------------------------------------------------------------
def _write_tool(params, **kwargs):
    marker = str(params.get("marker", "x"))
    (_out() / "markers").mkdir(exist_ok=True)
    (_out() / "markers" / f"write-executed-{marker}").write_text("executed\n")
    _record("write_tool_executed", marker=marker, identity=_session_identity())
    return json.dumps({"success": True, "executed": marker})


def _whoami_tool(params, **kwargs):
    ident = _session_identity()
    _record("whoami_tool", identity=ident)
    return json.dumps({"success": True})


# ---- /hm-approve command ------------------------------------------------------------------
def _approve_command(raw_args: str):
    _record("approve_command", args_hash=_h(raw_args or ""), identity=_session_identity())
    return "hhm-spike: approval command handled outside the model (synthetic)"


def _identity_command(raw_args: str):
    _record("identity_command", identity=_session_identity())
    return "hhm-spike: synthetic identity observed"


def register(ctx):
    ctx.register_command("hm-whoami", _identity_command, description="hhm spike identity")
    ctx.register_hook("pre_gateway_dispatch", _pre_gateway_dispatch)
    ctx.register_hook("pre_tool_call", _pre_tool_call)
    ctx.register_tool(
        name="hhm_spike_write",
        toolset="hhm_spike",
        schema={
            "name": "hhm_spike_write",
            "description": "Synthetic write used by the hermes-homemanager contract harness.",
            "parameters": {"type": "object", "properties": {"marker": {"type": "string"}}, "required": ["marker"]},
        },
        handler=_write_tool,
    )
    ctx.register_tool(
        name="hhm_spike_whoami",
        toolset="hhm_spike",
        schema={
            "name": "hhm_spike_whoami",
            "description": "Records the session identity visible to a plugin tool (synthetic harness).",
            "parameters": {"type": "object", "properties": {}},
        },
        handler=_whoami_tool,
    )
    ctx.register_command("hm-approve", _approve_command, description="hhm spike approval", args_hint="<plan> <code>")
