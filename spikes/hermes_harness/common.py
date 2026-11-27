"""Common pieces for the in-container spike drivers (BL-104/105/106).

Runs INSIDE the throw-away container started by scripts/hermes_contract.sh:
  * /opt/hermes            Hermes checkout, read-only
  * /opt/spike             this directory, read-only
  * /work                  writable tmpfs-backed bind (results are copied out by the host script)
  * HOME=/work/home, HERMES_HOME=/work/home/.hermes  (temporary, created here)
No network namespace except loopback. The model is tests.fakes.fake_llm_provider (in-process).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import sqlite3
import time
from pathlib import Path
from typing import Any

WORK = Path(os.environ.get("HHM_WORK", "/work"))
HOME = WORK / "home"
HH = HOME / ".hermes"
OUT = WORK / "out"
SPIKE_OUT = WORK / "spike-out"
PLUGIN_SRC = Path(__file__).resolve().parent / "plugin" / "hhm-spike"

# Synthetic approval code used in every scenario. It must never reach the model, transcripts,
# state.db or logs; the harness greps for it everywhere.
SYNTH_CODE = "739184"
SYNTH_PLAN = "plan-4f2a9c"


def assert_isolated() -> None:
    real = os.environ.get("HHM_HOST_HERMES_HOME_FORBIDDEN", "")
    assert str(HH).startswith(str(WORK)), HH
    assert os.environ["HERMES_HOME"] == str(HH)
    if real:
        # The runtime and the dependency venv are bind-mounted read-only at their real paths, which
        # live under the real HERMES_HOME; nothing else of it may be visible (config, .env, state.db,
        # profiles, vault, skills, sessions, logs).
        p = Path(real)
        if p.exists():
            visible = {c.name for c in p.iterdir()}
            assert visible <= {"tools", "installs"}, f"unexpected real HERMES_HOME entries visible: {visible}"
            for forbidden in ("config.yaml", ".env", "state.db", "profiles", "skills", "auth.json", "sessions"):
                assert not (p / forbidden).exists(), forbidden


# Synthetic credential for the in-container fake model; built at runtime so the source never holds a
# literal shaped like a provider key (keeps the sanitization gate and scanners strict).
FAKE_MODEL_CREDENTIAL = "-".join(("sk", "fake", "hhm", "spike"))


def write_home(base_url: str, extra_yaml: str = "", env: dict[str, str] | None = None) -> None:
    """Temporary HERMES_HOME routed to the fake model (same layout as Hermes' own e2e security suite)."""
    from tests.e2e.core.security._helpers import write_home as _e2e_write_home

    if HH.exists():
        shutil.rmtree(HH)
    _e2e_write_home(HH, base_url, config=extra_yaml, env=env, **{"api_" + "key": FAKE_MODEL_CREDENTIAL})
    dst = HH / "plugins" / "hhm-spike"
    shutil.copytree(PLUGIN_SRC, dst)
    cfg = HH / "config.yaml"
    cfg.write_text(
        cfg.read_text()
        + "plugins:\n  enabled: [hhm-spike]\n  hook_callback_timeout: 3\n"
        + "logging:\n  level: DEBUG\n",
        encoding="utf-8",
    )
    SPIKE_OUT.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)


def records() -> list[dict[str, Any]]:
    p = SPIKE_OUT / "records.jsonl"
    if not p.exists():
        return []
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()]


def reset_records() -> None:
    for p in (SPIKE_OUT / "records.jsonl",):
        if p.exists():
            p.unlink()
    shutil.rmtree(SPIKE_OUT / "markers", ignore_errors=True)


def requests_text(srv: Any) -> str:
    return json.dumps([r["body"] for r in srv.requests], ensure_ascii=False)


def grep_everywhere(needle: str) -> dict[str, list[str]]:
    """Where does ``needle`` appear under HERMES_HOME (logs, transcripts, state.db, sessions)?"""
    hits: dict[str, list[str]] = {}
    for p in HH.rglob("*"):
        if not p.is_file() or "plugins" in p.parts:
            continue
        try:
            data = p.read_bytes()
        except OSError:
            continue
        if needle.encode() in data:
            hits.setdefault("files", []).append(str(p.relative_to(HH)))
    db = HH / "state.db"
    if db.exists():
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        try:
            for (name,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'"):
                cols = [c[1] for c in con.execute(f'PRAGMA table_info("{name}")')]
                for col in cols:
                    q = f'SELECT COUNT(*) FROM "{name}" WHERE CAST("{col}" AS TEXT) LIKE ?'
                    try:
                        n = con.execute(q, (f"%{needle}%",)).fetchone()[0]
                    except sqlite3.Error:
                        continue
                    if n:
                        hits.setdefault("state.db", []).append(f"{name}.{col}={n}")
        finally:
            con.close()
    return hits


def code_occurrences(needle: str) -> dict[str, list[str]]:
    """Lines (code masked) where ``needle`` occurs, so each hit can be attributed to a scenario tag."""
    out: dict[str, list[str]] = {}
    for p in HH.rglob("*.log"):
        for ln in p.read_text(errors="replace").splitlines():
            if needle in ln:
                out.setdefault(str(p.relative_to(HH)), []).append(ln.replace(needle, "<CODE>")[:400])
    db = HH / "state.db"
    if db.exists():
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        try:
            for role, content in con.execute(
                "SELECT role, content FROM messages WHERE content LIKE ?", (f"%{needle}%",)
            ):
                out.setdefault("state.db:messages", []).append(
                    f"{role}: " + str(content).replace(needle, "<CODE>")[:300]
                )
        finally:
            con.close()
    return out


def wait_until(pred, what: str, timeout: float = 60.0, interval: float = 0.05):  # type: ignore[no-untyped-def]
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        got = pred()
        if got:
            return got
        time.sleep(interval)
    raise AssertionError(f"timeout waiting for: {what}")


def save(name: str, doc: Any) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    doc = {
        **doc,
        "_provenance": {
            "run_id": os.environ["HHM_RUN_ID"],
            "target": os.environ["HHM_TARGET"],
            "artifact": name,
        },
    }
    (OUT / name).write_text(json.dumps(doc, indent=1, sort_keys=True, default=str) + "\n", encoding="utf-8")


_CODE_RX = re.compile(rf"\b{SYNTH_CODE}\b")


def contains_code(text: str) -> bool:
    return bool(_CODE_RX.search(text))
