"""BL-105 extra: what happens when the pre_tool_call DISPATCHER itself raises (not a callback).

In-process, inside the throw-away container: the plugin is discovered on the temporary
HERMES_HOME and ``hermes_cli.plugins._dispatch_pre_tool_call_hooks`` is replaced IN MEMORY by a
function that raises. Nothing on disk is modified. Then ``model_tools.handle_function_call``
(the single tool-dispatch entry point used by the agent loop) is called for the blocked tool.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, "/opt/hermes")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import HH, HOME, SPIKE_OUT, assert_isolated, records, reset_records, save, write_home


def main() -> None:
    assert_isolated()
    write_home("http://127.0.0.1:9/v1", 'approvals:\n  mode: "off"\n')
    os.environ.update(
        HOME=str(HOME),
        HERMES_HOME=str(HH),
        HHM_SPIKE_OUT=str(SPIKE_OUT),
        HERMES_YOLO_MODE="1",
        HERMES_STATE_DB_GUARD_BYPASS="1",
    )
    import hermes_cli.plugins as plugins
    import model_tools

    plugins.discover_plugins()
    out = {}

    reset_records()
    normal = model_tools.handle_function_call("hhm_spike_write", {"marker": "normal"})
    out["normal_dispatch"] = {
        "result": normal[:200],
        "executed": (SPIKE_OUT / "markers" / "write-executed-normal").exists(),
    }

    def boom(*a, **k):
        raise RuntimeError("synthetic dispatcher failure")

    original = plugins._dispatch_pre_tool_call_hooks
    plugins._dispatch_pre_tool_call_hooks = boom
    try:
        reset_records()
        broken = model_tools.handle_function_call("hhm_spike_write", {"marker": "dispatcher-raised"})
    finally:
        plugins._dispatch_pre_tool_call_hooks = original
    out["dispatcher_raises"] = {
        "result": broken[:200],
        "executed": (SPIKE_OUT / "markers" / "write-executed-dispatcher-raised").exists(),
        "guard_records": [r for r in records() if r["kind"] == "tool_guard"],
    }
    save("bl105_dispatcher.json", out)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
