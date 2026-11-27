"""Shared fixtures. Tests never touch the network or real systems (TESTING §1)."""

from __future__ import annotations

import socket
from collections.abc import Iterator

import pytest

from hermes_homemanager.connector import Simulator, TargetRef
from hermes_homemanager.domain import (
    Action,
    ActionList,
    EffectClass,
    KeyEvent,
    KeyEventKind,
    Level,
    Operation,
    OperationKind,
    ProgrammingPlan,
    SystemInventory,
)
from hermes_homemanager.fixtures import generate_system

NOW = 1_800_000_000


class _NoNetwork(socket.socket):
    def connect(self, *args: object, **kwargs: object) -> None:  # type: ignore[override]
        raise RuntimeError("network access is forbidden in tests")

    def connect_ex(self, *args: object, **kwargs: object) -> int:  # type: ignore[override]
        raise RuntimeError("network access is forbidden in tests")


@pytest.fixture(autouse=True)
def _block_network(monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest) -> None:
    if request.node.get_closest_marker("hermes"):
        return
    monkeypatch.setattr(socket, "socket", _NoNetwork)
    monkeypatch.setattr(socket, "create_connection", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("no network")))


class Clock:
    def __init__(self, now: int = NOW) -> None:
        self.now = now

    def __call__(self) -> int:
        return self.now


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def system_a() -> tuple[SystemInventory, dict[KeyEvent, ActionList]]:
    return generate_system(101, letter="A")


@pytest.fixture
def sim(clock: Clock, system_a: tuple[SystemInventory, dict[KeyEvent, ActionList]]) -> Iterator[Simulator]:
    s = Simulator(clock)
    inv, state = system_a
    s.add_system(inv, state)
    yield s
    # Global invariant (Gate A): no programming test may produce a physical effect.
    assert s.physical_effects.count == 0, s.physical_effects.log


@pytest.fixture
def target(system_a: tuple[SystemInventory, dict[KeyEvent, ActionList]]) -> TargetRef:
    return TargetRef(system_code=system_a[0].system.system_code)


def make_plan(
    inv: SystemInventory,
    state: dict[KeyEvent, ActionList],
    snapshot_digest: str,
    *,
    n_ops: int = 3,
    plan_id: str = "plan-001",
    created_by: str = "op-alice",
) -> ProgrammingPlan:
    """Build a valid L2 plan that replaces the click action of the first ``n_ops`` programmed inputs."""
    ops = []
    programmed = sorted((k for k in state if k.event is KeyEventKind.CLICK), key=lambda k: k.key)
    shade_or_relay = [d for d in inv.devices if "OFF" in d.allowed_actions or "CLOSE" in d.allowed_actions]
    for i, ke in enumerate(programmed[:n_ops]):
        before = state[ke]
        dev = shade_or_relay[i % len(shade_or_relay)]
        code = "OFF" if "OFF" in dev.allowed_actions else "CLOSE"
        intended = ActionList(
            actions=(Action(device_id=dev.device_id, action_code=code, environment_id=dev.environment_id),)
        )
        ops.append(
            Operation(
                op_id=f"op-{i + 1:03d}",
                operation="keyevent.actions.replace",
                effect_class=EffectClass.CONFIG_WRITE,
                kind=OperationKind.REPLACE,
                key_event=ke,
                expected_before=before,
                intended=intended,
                lot="lot-1",
            )
        )
    return ProgrammingPlan(
        plan_id=plan_id,
        target=inv.system,
        level=Level.L2,
        reference_snapshot_digest=snapshot_digest,
        operations=tuple(ops),
        lots=("lot-1",),
        pilot_op_id="op-001",
        created_by=created_by,
    )
