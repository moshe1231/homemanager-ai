"""Regressões sintéticas de envelope para SP01-R02."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from hermes_homemanager.audit import GENESIS, AuditFieldError, AuditLog, verify
from hermes_homemanager.domain.canonical import CanonicalizationError, canonical_bytes, sha256_hex

pytestmark = pytest.mark.security


def _write_record(path: Path, record: dict[str, Any]) -> None:
    record = dict(record)
    if "hash" in record:
        try:
            record["hash"] = sha256_hex({k: v for k, v in record.items() if k != "hash"})
        except CanonicalizationError:
            record["hash"] = "a" * 64
    path.write_bytes(json.dumps(record, sort_keys=True, separators=(",", ":")).encode() + b"\n")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("seq", True),
        ("seq", 1.0),
        ("seq", -1),
        ("seq", 0),
        ("seq", 2**53),
        ("ts", -1),
        ("ts", True),
        ("ts", 1.5),
        ("ts", 2**53),
        ("ts", None),
        ("prev", None),
        ("hash", None),
    ],
)
def test_invalid_envelope_is_structured_and_cannot_reopen(tmp_path: Path, field: str, value: Any) -> None:
    path = tmp_path / "audit.jsonl"
    record = {"seq": 1, "ts": 0, "prev": GENESIS, "hash": GENESIS, "event": "policy_decision"}
    record[field] = value
    if field == "hash":
        path.write_bytes(canonical_bytes(record) + b"\n")
    else:
        _write_record(path, record)
    before = path.read_bytes()
    result = verify(path)
    assert not result.ok
    assert result.records == 0 and result.head == GENESIS and result.bad_seq == 1
    with pytest.raises(ValueError, match="corrupted"):
        AuditLog(path)
    assert path.read_bytes() == before


@pytest.mark.parametrize("field", ["seq", "ts", "prev", "hash"])
def test_missing_envelope_field_cannot_reopen(tmp_path: Path, field: str) -> None:
    path = tmp_path / "audit.jsonl"
    record = {"seq": 1, "ts": 0, "prev": GENESIS, "hash": GENESIS, "event": "policy_decision"}
    del record[field]
    _write_record(path, record)
    result = verify(path)
    assert not result.ok and result.bad_seq == 1
    with pytest.raises(ValueError, match="corrupted"):
        AuditLog(path)


@pytest.mark.parametrize("value", [1.5, float("nan"), float("inf"), "\ud800", {"nested": 1.5}])
def test_noncanonical_values_return_structured_failure(tmp_path: Path, value: Any) -> None:
    path = tmp_path / "audit.jsonl"
    _write_record(
        path,
        {"seq": 1, "ts": 0, "prev": GENESIS, "hash": GENESIS, "event": "policy_decision", "count": value},
    )
    result = verify(path)
    assert not result.ok and result.records == 0 and result.head == GENESIS and result.bad_seq == 1
    with pytest.raises(ValueError, match="corrupted"):
        AuditLog(path)


@pytest.mark.parametrize("timestamp", [-1, True, 1.5, 2**53])
def test_append_rejects_invalid_timestamp_without_write(tmp_path: Path, timestamp: Any) -> None:
    path = tmp_path / "audit.jsonl"
    with pytest.raises(AuditFieldError):
        AuditLog(path).append(timestamp, event="policy_decision")
    assert not path.exists()


def test_boundary_timestamps_can_be_verified_and_reopened(tmp_path: Path) -> None:
    path = tmp_path / "audit.jsonl"
    log = AuditLog(path)
    log.append(0, event="policy_decision")
    log.append(2**53 - 1, event="session_start")
    assert verify(path, expected_head=log.head).ok
    assert AuditLog(path).head == log.head


def test_valid_prefix_is_preserved_in_failure_result(tmp_path: Path) -> None:
    path = tmp_path / "audit.jsonl"
    log = AuditLog(path)
    first = log.append(0, event="policy_decision")
    record = {"seq": 2, "prev": log.head, "event": "session_start"}
    record["hash"] = sha256_hex(record)
    with path.open("ab") as fh:
        fh.write(canonical_bytes(record) + b"\n")
    result = verify(path)
    assert not result.ok and result.records == 1 and result.head == first["hash"] and result.bad_seq == 2
    with pytest.raises(ValueError, match="corrupted"):
        AuditLog(path)


@pytest.mark.parametrize(
    "raw", [b"\xff\n", b"[" * 1200 + b"0" + b"]" * 1200 + b"\n"], ids=["invalid-utf8", "deep-json"]
)
def test_decoding_failures_are_structured(tmp_path: Path, raw: bytes) -> None:
    path = tmp_path / "audit.jsonl"
    path.write_bytes(raw)
    result = verify(path)
    assert not result.ok and result.bad_seq == 1
    with pytest.raises(ValueError, match="corrupted"):
        AuditLog(path)


def test_canonicalization_exception_is_structured_and_redacted(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from hermes_homemanager.audit import log as audit_module

    path = tmp_path / "audit.jsonl"
    AuditLog(path).append(0, event="policy_decision")
    sensitive = "SYNTHETIC_canonicalization_detail"

    def fail_canonicalization(value: Any) -> bytes:
        raise CanonicalizationError(sensitive)

    monkeypatch.setattr(audit_module, "canonical_bytes", fail_canonicalization)
    result = verify(path)
    assert not result.ok and result.bad_seq == 1
    assert "canonicalization" in (result.error or "") and sensitive not in (result.error or "")
    with pytest.raises(ValueError, match="corrupted") as exc:
        AuditLog(path)
    assert sensitive not in str(exc.value)


def test_recomputed_record_with_wrong_previous_hash_cannot_reopen(tmp_path: Path) -> None:
    path = tmp_path / "audit.jsonl"
    record = {"seq": 1, "ts": 0, "prev": "a" * 64, "event": "policy_decision"}
    record["hash"] = sha256_hex(record)
    path.write_bytes(canonical_bytes(record) + b"\n")
    result = verify(path)
    assert not result.ok and result.bad_seq == 1 and "chain break" in (result.error or "")
    with pytest.raises(ValueError, match="corrupted"):
        AuditLog(path)
