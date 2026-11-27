"""AUD-01..03: tamper-evident, minimised audit log (ADR-0011)."""

from __future__ import annotations

import json
import os
import stat
from pathlib import Path

import pytest

from hermes_homemanager.audit import GENESIS, AuditDigest, AuditFieldError, AuditLog, verify

pytestmark = pytest.mark.security
H = "f" * 64


def _fill(path: Path, n: int = 5) -> AuditLog:
    log = AuditLog(path)
    for i in range(n):
        log.append(
            1_800_000_000 + i,
            event="policy_decision",
            operator_id=AuditDigest("op-alice"),
            operation_id="inventory.read",
            decision="allow",
            system_digest=AuditDigest(H),
            count=i,
        )
    return log


def _lines(path: Path) -> list[bytes]:
    return path.read_bytes().splitlines(keepends=True)


def test_aud01_records_are_chained_and_verifiable(tmp_path: Path) -> None:
    p = tmp_path / "audit.jsonl"
    log = _fill(p)
    res = verify(p, expected_head=log.head)
    assert res.ok and res.records == 5 and res.head == log.head
    first = json.loads(_lines(p)[0])
    assert first["prev"] == GENESIS and first["seq"] == 1


def test_aud01_log_file_is_private(tmp_path: Path) -> None:
    p = tmp_path / "audit.jsonl"
    _fill(p, 1)
    assert stat.S_IMODE(os.stat(p).st_mode) == 0o600


def test_aud01_reopen_continues_the_chain(tmp_path: Path) -> None:
    p = tmp_path / "audit.jsonl"
    head = _fill(p, 2).head
    log2 = AuditLog(p)
    assert log2.head == head
    log2.append(1_800_000_100, event="session_start", operator_id=AuditDigest("op-alice"))
    assert verify(p).ok and verify(p).records == 3


@pytest.mark.parametrize(
    "fields",
    [
        {"event": "policy_decision", "password": "hunter2hunter2"},
        {"event": "policy_decision", "totp_code": "123456"},
        {"event": "policy_decision", "device_name": "Lustre da sala"},
        {"event": "policy_decision", "note": "free text"},
        {"event": "policy_decision", "operator_id": "has spaces and <html>"},
        {"event": "policy_decision", "system_digest": "not-a-digest"},
        {"event": "policy_decision", "count": -1},
        {"event": "policy_decision", "count": True},
        {"event": "policy_decision", "factor_ok": "yes"},
        {"event": "free text event"},
        {"operator_id": AuditDigest("op-alice")},
        {"event": "policy_decision", "seq": 99},
        {"event": "policy_decision", "hash": H},
    ],
)
def test_aud02_disallowed_fields_and_shapes_are_rejected(tmp_path: Path, fields: dict) -> None:  # type: ignore[type-arg]
    log = AuditLog(tmp_path / "audit.jsonl")
    with pytest.raises(AuditFieldError):
        log.append(1, **fields)
    assert not (tmp_path / "audit.jsonl").exists()


def test_aud02_rejects_negative_timestamp(tmp_path: Path) -> None:
    with pytest.raises(AuditFieldError):
        AuditLog(tmp_path / "a.jsonl").append(-1, event="policy_decision")


@pytest.mark.parametrize("attack", ["modify", "delete", "insert", "reorder", "reformat", "garbage", "array"])
def test_aud03_tampering_is_detected(tmp_path: Path, attack: str) -> None:
    p = tmp_path / "audit.jsonl"
    _fill(p)
    lines = _lines(p)
    if attack == "modify":
        rec = json.loads(lines[2])
        rec["decision"] = "deny"
        lines[2] = json.dumps(rec, separators=(",", ":"), sort_keys=True).encode() + b"\n"
    elif attack == "delete":
        del lines[2]
    elif attack == "insert":
        lines.insert(2, lines[1])
    elif attack == "reorder":
        lines[1], lines[2] = lines[2], lines[1]
    elif attack == "reformat":
        lines[0] = json.dumps(json.loads(lines[0]), indent=1).replace("\n", " ").encode() + b"\n"
    elif attack == "garbage":
        lines[3] = b"{not json\n"
    elif attack == "array":
        lines[3] = b"[1,2]\n"
    p.write_bytes(b"".join(lines))
    res = verify(p)
    assert not res.ok
    with pytest.raises(ValueError, match="corrupted"):
        AuditLog(p)


def test_aud03_recomputed_chain_is_not_detected_without_anchor(tmp_path: Path) -> None:
    """Documents the limit (ADR-0011): an attacker who rewrites the WHOLE chain passes verify()
    unless the head was anchored elsewhere. With the anchor, truncation/rewrite is detected."""
    p = tmp_path / "audit.jsonl"
    anchored = _fill(p).head
    lines = _lines(p)[:3]
    p.write_bytes(b"".join(lines))  # truncation keeps a valid chain
    assert verify(p).ok
    res = verify(p, expected_head=anchored)
    assert not res.ok and "anchored head" in (res.error or "")


def test_aud03_forged_record_with_disallowed_field_is_detected(tmp_path: Path) -> None:
    from hermes_homemanager.audit.log import _record_hash
    from hermes_homemanager.domain.canonical import canonical_bytes

    p = tmp_path / "audit.jsonl"
    log = _fill(p, 1)
    rec = {"seq": 2, "ts": 5, "prev": log.head, "event": "policy_decision", "secret": "s3cr3tvalue"}
    rec["hash"] = _record_hash(rec)
    with p.open("ab") as fh:
        fh.write(canonical_bytes(rec) + b"\n")
    res = verify(p)
    assert not res.ok and "not allowed" in (res.error or "")


def test_aud01_short_writes_are_completed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """os.write may write fewer bytes than requested; the record must still be complete."""
    real_write = os.write

    def one_byte_at_a_time(fd: int, data: bytes) -> int:
        return real_write(fd, bytes(data[:1]))

    monkeypatch.setattr(os, "write", one_byte_at_a_time)
    p = tmp_path / "audit.jsonl"
    log = _fill(p, 2)
    monkeypatch.undo()
    assert verify(p, expected_head=log.head).ok
