"""Regressões sintéticas de minimização para SP01-R05."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from hermes_homemanager.audit import AuditFieldError, AuditLog, verify
from hermes_homemanager.domain.approval import ApprovalChannel, ApprovalStatus
from hermes_homemanager.domain.effects import EffectClass
from hermes_homemanager.domain.execution import OperationStatus
from hermes_homemanager.policy.decide import DenyReason

pytestmark = pytest.mark.security

CORRELATION_FIELDS = (
    "operator_id",
    "identity_digest",
    "system_digest",
    "plan_hash",
    "scope_digest",
    "approval_id",
    "execution_id",
    "op_id",
    "before_digest",
    "after_digest",
)


@pytest.mark.parametrize("field", CORRELATION_FIELDS)
@pytest.mark.parametrize("value", ["SYNTHETIC_sensitive_value", "123456", "a" * 64, "op-alice"])
def test_correlation_fields_do_not_trust_raw_strings(tmp_path: Path, field: str, value: str) -> None:
    path = tmp_path / "audit.jsonl"
    with pytest.raises(AuditFieldError) as exc:
        AuditLog(path).append(0, event="policy_decision", **{field: value})
    assert value not in str(exc.value)
    assert not path.exists()


@pytest.mark.parametrize("field", CORRELATION_FIELDS)
def test_computed_digest_preserves_internal_correlation_without_literal_text(tmp_path: Path, field: str) -> None:
    from hermes_homemanager.audit import AuditDigest

    source = "op-SYNTHETIC-internal-correlation"
    digest = AuditDigest(source)
    assert digest == AuditDigest(source)
    assert digest != AuditDigest("op-SYNTHETIC-other")
    assert source not in repr(digest)
    path = tmp_path / "audit.jsonl"
    first = AuditLog(path).append(0, event="policy_decision", **{field: digest})
    second = AuditLog(path).append(1, event="policy_decision", **{field: AuditDigest(source)})
    assert first[field] == second[field] == digest.hexdigest
    assert source.encode() not in path.read_bytes()
    assert verify(path).ok and verify(path).records == 2


def test_digest_constructor_computes_even_if_input_looks_like_digest(tmp_path: Path) -> None:
    from hermes_homemanager.audit import AuditDigest

    source = "a" * 64
    digest = AuditDigest(source)
    assert digest.hexdigest != source
    path = tmp_path / "audit.jsonl"
    record = AuditLog(path).append(0, event="policy_decision", plan_hash=digest)
    assert record["plan_hash"] == digest.hexdigest
    assert source.encode() not in path.read_bytes()


def test_digest_failure_is_redacted() -> None:
    import traceback

    from hermes_homemanager.audit import AuditDigest

    sensitive = "SYNTHETIC_sensitive_key"
    with pytest.raises(AuditFieldError) as exc:
        AuditDigest({sensitive: 1.5})
    assert sensitive not in "".join(traceback.format_exception(exc.value))


@pytest.mark.parametrize("field", ["event", "reason", "status", "channel", "effect_class", "decision", "operation_id"])
@pytest.mark.parametrize("value", ["SYNTHETIC_sensitive_value", "123456", "a" * 64])
def test_closed_vocabulary_rejects_sensitive_valid_shaped_text(tmp_path: Path, field: str, value: str) -> None:
    path = tmp_path / "audit.jsonl"
    fields = {"event": "policy_decision", field: value}
    with pytest.raises(AuditFieldError) as exc:
        AuditLog(path).append(0, **fields)
    assert value not in str(exc.value)
    assert not path.exists()


@pytest.mark.parametrize(
    ("field", "values"),
    [
        ("reason", list(DenyReason)),
        ("status", [*OperationStatus, *ApprovalStatus]),
        ("channel", list(ApprovalChannel)),
        ("effect_class", list(EffectClass)),
        ("decision", ["allow", "deny"]),
        ("operation_id", ["inventory.read", "keyevent.actions.replace"]),
    ],
)
def test_known_vocabularies_roundtrip(tmp_path: Path, field: str, values: list[Any]) -> None:
    path = tmp_path / "audit.jsonl"
    log = AuditLog(path)
    for value in values:
        result = log.append(0, event="policy_decision", **{field: value})
        assert result[field] == value
    assert verify(path, expected_head=log.head).ok


def test_error_does_not_echo_unknown_field_name(tmp_path: Path) -> None:
    sensitive = "SYNTHETIC_sensitive_field"
    with pytest.raises(AuditFieldError) as exc:
        AuditLog(tmp_path / "audit.jsonl").append(0, event="policy_decision", **{sensitive: "x"})
    assert sensitive not in str(exc.value)


@pytest.mark.parametrize("field", ["event", "reason", "status", "operation_id", "operator_id"])
def test_invalid_serialized_value_is_redacted_and_cannot_reopen(tmp_path: Path, field: str) -> None:
    from hermes_homemanager.audit import GENESIS
    from hermes_homemanager.domain.canonical import canonical_bytes, sha256_hex

    sensitive = "SYNTHETIC_sensitive_value"
    record = {"seq": 1, "ts": 0, "prev": GENESIS, "event": "policy_decision", field: sensitive}
    record["hash"] = sha256_hex(record)
    path = tmp_path / "audit.jsonl"
    original = canonical_bytes(record) + b"\n"
    path.write_bytes(original)
    result = verify(path)
    assert not result.ok and result.records == 0 and result.bad_seq == 1
    assert sensitive not in (result.error or "")
    with pytest.raises(ValueError, match="corrupted") as exc:
        AuditLog(path)
    assert sensitive not in str(exc.value)
    assert path.read_bytes() == original


def test_rejected_append_does_not_advance_chain(tmp_path: Path) -> None:
    from hermes_homemanager.audit import AuditDigest

    path = tmp_path / "audit.jsonl"
    log = AuditLog(path)
    first = log.append(0, event="policy_decision", operator_id=AuditDigest("op-alice"))
    original = path.read_bytes()
    with pytest.raises(AuditFieldError):
        log.append(1, event="policy_decision", operator_id="op-alice")
    assert log.head == first["hash"] and path.read_bytes() == original
    second = log.append(2, event="session_start", operator_id=AuditDigest("op-alice"))
    assert second["seq"] == 2 and second["prev"] == first["hash"]
    assert first["operator_id"] == second["operator_id"]
    assert verify(path, expected_head=log.head).ok
