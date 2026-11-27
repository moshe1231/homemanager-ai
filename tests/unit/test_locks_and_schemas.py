"""BL-111 (lease concepts ported from the pilot skill) and BL-103 (versioned schemas).

The pilot skill had two lease tests: a second channel cannot take a live lease (it is told
``busy``), and only the owner can release it. These are the same behaviours expressed against
the product's LockManager contract, plus fencing-token properties the pilot did not have.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from hermes_homemanager.domain.locks import InMemoryLockManager
from hermes_homemanager.domain.schemas import SCHEMA_MODELS, schema_documents
from hermes_homemanager.errors import ErrorCode, HhmError

SYS = "a" * 64
ROOT = Path(__file__).resolve().parents[2]


def test_second_owner_cannot_take_a_live_lease() -> None:
    lm = InMemoryLockManager()
    first = lm.acquire(SYS, "exec-desktop", ttl_s=60, now=0)
    assert first is not None
    assert lm.acquire(SYS, "exec-telegram", ttl_s=60, now=10) is None  # busy


def test_only_owner_can_release_and_then_others_can_acquire() -> None:
    lm = InMemoryLockManager()
    a = lm.acquire(SYS, "a", ttl_s=60, now=0)
    assert a is not None
    impostor = a.model_copy(update={"owner": "b"})
    with pytest.raises(HhmError) as e:
        lm.release(impostor)
    assert e.value.code is ErrorCode.LOCKED
    lm.release(a)
    assert lm.acquire(SYS, "b", ttl_s=60, now=1) is not None
    with pytest.raises(HhmError):
        lm.release(a)  # already released


@pytest.mark.security
def test_fencing_tokens_strictly_increase_and_stale_holders_are_rejected() -> None:
    lm = InMemoryLockManager()
    a = lm.acquire(SYS, "a", ttl_s=10, now=0)
    assert a is not None
    lm.check(a, now=5)
    b = lm.acquire(SYS, "b", ttl_s=10, now=11)  # a expired; b takes over
    assert b is not None
    assert b.fencing_token > a.fencing_token
    with pytest.raises(HhmError) as e:
        lm.check(a, now=12)  # a resumes after a pause: its writes must be refused
    assert e.value.code is ErrorCode.STALE_FENCING_TOKEN
    lm.check(b, now=12)
    with pytest.raises(HhmError) as e:
        lm.check(b, now=21)
    assert e.value.code is ErrorCode.LOCKED


def test_owner_reacquire_renews_with_new_token_and_ttl_validation() -> None:
    lm = InMemoryLockManager()
    a1 = lm.acquire(SYS, "a", ttl_s=10, now=0)
    a2 = lm.acquire(SYS, "a", ttl_s=10, now=5)
    assert a1 is not None and a2 is not None
    assert a2.fencing_token == a1.fencing_token + 1
    with pytest.raises(HhmError) as error:
        lm.check(a1, now=6)
    assert error.value.code is ErrorCode.STALE_FENCING_TOKEN
    with pytest.raises(HhmError) as error:
        lm.release(a1)
    assert error.value.code is ErrorCode.LOCKED
    lm.check(a2, now=6)
    with pytest.raises(ValueError, match="ttl"):
        lm.acquire(SYS, "a", ttl_s=0, now=0)


def test_leases_are_per_system() -> None:
    lm = InMemoryLockManager()
    assert lm.acquire(SYS, "a", ttl_s=60, now=0) is not None
    assert lm.acquire("b" * 64, "b", ttl_s=60, now=0) is not None


@pytest.mark.security
def test_released_lease_is_no_longer_eligible_to_write() -> None:
    lm = InMemoryLockManager()
    lease = lm.acquire(SYS, "owner", ttl_s=60, now=0)
    assert lease is not None
    lm.release(lease)
    with pytest.raises(HhmError) as error:
        lm.check(lease, now=1)
    assert error.value.code is ErrorCode.LOCKED


# ---- BL-103: schemas are versioned and up to date --------------------------------------
@pytest.mark.parametrize("stem", sorted(schema_documents()))
def test_versioned_schema_files_match_the_models(stem: str) -> None:
    import importlib.util

    spec = importlib.util.spec_from_file_location("export_schemas", ROOT / "scripts" / "export_schemas.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    path = ROOT / "schemas" / f"{stem}.json"
    assert path.exists(), "run scripts/export_schemas.py"
    assert path.read_text(encoding="utf-8") == mod.render(schema_documents()[stem]), "run scripts/export_schemas.py"


def test_schemas_forbid_unknown_fields() -> None:
    for stem, doc in schema_documents().items():
        assert doc.get("additionalProperties") is False, stem
        assert doc["$id"].endswith("/v1")
    assert len(SCHEMA_MODELS) == len(schema_documents())


def test_plan_schema_has_no_float_numbers() -> None:
    text = json.dumps(schema_documents()["programming-plan.v1"])
    assert '"type": "number"' not in text
