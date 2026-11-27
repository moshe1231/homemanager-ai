"""SP01-R03: active leases and atomic in-process ownership, never broker persistence."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest

from hermes_homemanager.domain import locks as locks_module
from hermes_homemanager.domain.execution import Lease
from hermes_homemanager.domain.locks import InMemoryLockManager
from hermes_homemanager.errors import ErrorCode, HhmError

SYS = "a" * 64


@pytest.mark.parametrize(
    "updates",
    [
        {"system_digest": "b" * 64},
        {"owner": "impostor"},
        {"fencing_token": 2},
        {"expires_at": 61},
    ],
)
def test_forged_lease_cannot_check_or_release(updates: dict[str, object]) -> None:
    manager = InMemoryLockManager()
    lease = manager.acquire(SYS, "owner", ttl_s=60, now=0)
    assert lease is not None
    forged = lease.model_copy(update=updates)
    operations: tuple[Callable[[], None], ...] = (
        lambda: manager.check(forged, now=1),
        lambda: manager.release(forged),
    )
    for operation in operations:
        with pytest.raises(HhmError) as error:
            operation()
        assert error.value.code is ErrorCode.LOCKED
        manager.check(lease, now=1)
        assert manager.acquire(SYS, "other", ttl_s=60, now=1) is None


def test_nonexistent_lease_cannot_check_or_release() -> None:
    manager = InMemoryLockManager()
    lease = Lease(system_digest=SYS, owner="owner", fencing_token=1, expires_at=60)
    with pytest.raises(HhmError) as error:
        manager.check(lease, now=1)
    assert error.value.code is ErrorCode.LOCKED
    with pytest.raises(HhmError) as error:
        manager.release(lease)
    assert error.value.code is ErrorCode.LOCKED


@pytest.mark.parametrize("new_owner", ["owner", "other"])
def test_replacement_invalidates_old_check_and_release(new_owner: str) -> None:
    manager = InMemoryLockManager()
    old = manager.acquire(SYS, "owner", ttl_s=10, now=0)
    new = manager.acquire(SYS, new_owner, ttl_s=10, now=10)
    assert old is not None and new is not None
    with pytest.raises(HhmError) as error:
        manager.check(old, now=10)
    assert error.value.code is ErrorCode.STALE_FENCING_TOKEN
    with pytest.raises(HhmError) as error:
        manager.release(old)
    assert error.value.code is ErrorCode.LOCKED
    manager.check(new, now=10)


def test_expiry_is_checked_against_registered_deadline() -> None:
    manager = InMemoryLockManager()
    lease = manager.acquire(SYS, "owner", ttl_s=10, now=0)
    assert lease is not None
    manager.check(lease, now=9)
    with pytest.raises(HhmError) as error:
        manager.check(lease, now=10)
    assert error.value.code is ErrorCode.LOCKED
    with pytest.raises(HhmError) as error:
        manager.check(lease.model_copy(update={"expires_at": 100}), now=10)
    assert error.value.code is ErrorCode.LOCKED


def test_two_concurrent_owners_cannot_both_acquire(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pause real lease construction to expose the read/create/publish race deterministically."""
    manager = InMemoryLockManager()
    first_constructing = Event()
    resume_first = Event()
    second_started = Event()

    def slow_lease(**fields: object) -> Lease:
        if fields["owner"] == "first":
            first_constructing.set()
            assert resume_first.wait(timeout=5)
        return Lease.model_validate(fields)

    def acquire_second() -> Lease | None:
        second_started.set()
        return manager.acquire(SYS, "second", ttl_s=60, now=0)

    monkeypatch.setattr(locks_module, "Lease", slow_lease)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(manager.acquire, SYS, "first", 60, 0)
        try:
            assert first_constructing.wait(timeout=5)
            second = pool.submit(acquire_second)
            assert second_started.wait(timeout=5)
            # The first acquire has not published its lease; a second acquire must wait.
            assert not second.done()
        finally:
            resume_first.set()
        first_lease = first.result(timeout=5)
        assert first_lease is not None
        assert second.result(timeout=5) is None
    manager.check(first_lease, now=1)
