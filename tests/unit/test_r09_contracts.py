"""SP01-R09: schema versions and Unicode canonical bytes across supported Python runtimes."""

from __future__ import annotations

import hashlib

import pytest
from pydantic import ValidationError

from hermes_homemanager.domain import SystemSnapshot
from hermes_homemanager.domain.canonical import canonical_bytes, sha256_hex
from hermes_homemanager.domain.plan import ProgrammingPlan
from hermes_homemanager.domain.schemas import schema_documents
from tests.conftest import NOW, make_plan


@pytest.mark.parametrize("version", [2, 0, -1, True, False, 1.0, "1"])
def test_r09_unknown_or_non_integer_versions_are_rejected(system_a: tuple, version: object) -> None:
    inv, state = system_a
    snap = SystemSnapshot.build(inv.system, NOW, state)
    plan = make_plan(inv, state, snap.digest)
    for model in (snap, plan):
        doc = model.model_dump(mode="json")
        doc["schema_version"] = version
        with pytest.raises(ValidationError):
            type(model).model_validate(doc)


def test_r09_json_schema_exposes_only_supported_version() -> None:
    for stem in ("programming-plan.v1", "system-snapshot.v1"):
        version = schema_documents()[stem]["properties"]["schema_version"]
        assert version["type"] == "integer"
        assert version["minimum"] == version["maximum"] == 1


@pytest.mark.parametrize(
    "value,expected",
    [
        ({"\ue000": 1, "\U00010000": 2, "\r": 3, "1": 4}, '{"\\r":3,"1":4,"\U00010000":2,"\ue000":1}'),
        ({"é": {"\uffff": 1, "\U0001f600": "e\u0301"}}, '{"é":{"\U0001f600":"e\u0301","\uffff":1}}'),
    ],
)
def test_r09_unicode_utf16_vectors(value: object, expected: str) -> None:
    raw = expected.encode("utf-8")
    assert canonical_bytes(value) == raw
    assert sha256_hex(value) == hashlib.sha256(raw).hexdigest()


def test_r09_digest_representation_and_scope_contract(system_a: tuple) -> None:
    inv, state = system_a
    snap = SystemSnapshot.build(inv.system, NOW, state)
    plan = make_plan(inv, state, snap.digest)
    assert ProgrammingPlan.model_validate_json(plan.model_dump_json()).plan_hash == plan.plan_hash
    for digest in (snap.digest, plan.plan_hash, plan.scope_digest, plan.target.digest):
        assert len(digest) == 64
        assert all(c in "0123456789abcdef" for c in digest)
    # Scope is a digest, not an embedded free-form scope document in the approval record.
    assert "scope_digest" in schema_documents()["approval-record.v1"]["properties"]
    assert "scope" not in schema_documents()["approval-record.v1"]["properties"]
