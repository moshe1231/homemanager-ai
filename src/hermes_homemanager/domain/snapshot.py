"""Full-scope key-event snapshots and diffs (PROGRAMMING-ENGINE §2, §3 steps 2 and 15)."""

from __future__ import annotations

from pydantic import model_validator

from hermes_homemanager.domain.canonical import sha256_hex
from hermes_homemanager.domain.system import ActionList, KeyEvent, KeyEventState, SystemIdentity
from hermes_homemanager.domain.types import EpochSeconds, FrozenModel, SchemaVersion

__all__ = ["KeyEventChange", "SystemSnapshot", "diff_snapshots"]


class SystemSnapshot(FrozenModel):
    """State of every key event of one system at one moment.

    The digest covers the system identity and the states only, not ``taken_at``, so two
    snapshots of an unchanged system have the same digest.
    """

    schema_version: SchemaVersion = 1
    system: SystemIdentity
    taken_at: EpochSeconds
    states: tuple[KeyEventState, ...]

    @model_validator(mode="after")
    def _sorted_unique(self) -> SystemSnapshot:
        keys = [s.key_event.key for s in self.states]
        if len(set(keys)) != len(keys):
            raise ValueError("duplicate key event in snapshot")
        if keys != sorted(keys):
            raise ValueError("snapshot states must be sorted by key event")
        return self

    @classmethod
    def build(cls, system: SystemIdentity, taken_at: int, states: dict[KeyEvent, ActionList]) -> SystemSnapshot:
        ordered = sorted(states.items(), key=lambda kv: kv[0].key)
        return cls(
            system=system,
            taken_at=taken_at,
            states=tuple(KeyEventState(key_event=k, actions=v) for k, v in ordered),
        )

    @property
    def digest(self) -> str:
        doc = self.model_dump(mode="json")
        doc.pop("taken_at")
        return sha256_hex(doc)

    def as_mapping(self) -> dict[str, ActionList]:
        return {s.key_event.key: s.actions for s in self.states}

    def get(self, key_event: KeyEvent) -> ActionList | None:
        return self.as_mapping().get(key_event.key)


class KeyEventChange(FrozenModel):
    key: str
    before: ActionList | None
    after: ActionList | None


def diff_snapshots(before: SystemSnapshot, after: SystemSnapshot) -> tuple[KeyEventChange, ...]:
    """Every key event whose action list differs (including positions that appeared or vanished).

    Raises ``ValueError`` if the snapshots belong to different systems: a diff across systems
    is meaningless and would hide a wrong-target error (T-09).
    """
    if before.system.digest != after.system.digest:
        raise ValueError("cannot diff snapshots of different systems")
    a, b = before.as_mapping(), after.as_mapping()
    changes = []
    for key in sorted(set(a) | set(b)):
        if a.get(key) != b.get(key):
            changes.append(KeyEventChange(key=key, before=a.get(key), after=b.get(key)))
    return tuple(changes)
