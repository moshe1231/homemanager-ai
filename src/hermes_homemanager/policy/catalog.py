"""Closed operation catalog (ADR-0008).

Every operation the product can ever ask an adapter to perform is listed here with its
effect class and minimum level. An operation id that is not in the catalog is UNKNOWN
and always denied. The catalog never contains ACTUATE, SYSTEM_CRITICAL, COMMERCIAL or
UNKNOWN entries: constructing such a catalog raises (L4 is not implemented).

``available`` marks entries whose adapter support does not exist yet; the policy denies
them with ``NOT_AVAILABLE`` until a later sprint implements and qualifies them.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from types import MappingProxyType

from pydantic import model_validator

from hermes_homemanager.domain.effects import FORBIDDEN_EFFECT_CLASSES, WRITE_EFFECT_CLASSES, EffectClass, Level
from hermes_homemanager.domain.types import FrozenModel, Identifier

__all__ = ["DEFAULT_CATALOG", "CatalogEntry", "OperationCatalog"]

_MIN_LEVEL_FOR_EFFECT = {
    EffectClass.CONFIG_WRITE: Level.L2,
    EffectClass.REGISTRY_WRITE: Level.L3,
}


class CatalogEntry(FrozenModel):
    operation_id: Identifier
    effect_class: EffectClass
    min_level: Level
    requires_plan: bool
    reversible: bool
    available: bool
    description: str

    @model_validator(mode="after")
    def _coherent(self) -> CatalogEntry:
        if self.effect_class in FORBIDDEN_EFFECT_CLASSES:
            raise ValueError(f"{self.operation_id}: effect class {self.effect_class} is not allowed in the catalog")
        if self.min_level is Level.L4:
            raise ValueError(f"{self.operation_id}: L4 operations are not implemented")
        if self.effect_class is EffectClass.READ:
            if self.min_level not in (Level.L0, Level.L1) or self.requires_plan:
                raise ValueError(f"{self.operation_id}: READ operations are L0/L1 and need no plan")
        elif self.min_level is not _MIN_LEVEL_FOR_EFFECT[self.effect_class] or not self.requires_plan:
            raise ValueError(f"{self.operation_id}: write operations need a plan and their exact level")
        return self


class OperationCatalog:
    """Immutable mapping ``operation_id -> CatalogEntry``."""

    def __init__(self, entries: Iterable[CatalogEntry]) -> None:
        table: dict[str, CatalogEntry] = {}
        for e in entries:
            if e.operation_id in table:
                raise ValueError(f"duplicate catalog entry {e.operation_id}")
            table[e.operation_id] = e
        self._entries: Mapping[str, CatalogEntry] = MappingProxyType(table)

    def get(self, operation_id: str) -> CatalogEntry | None:
        return self._entries.get(operation_id)

    def entries(self) -> tuple[CatalogEntry, ...]:
        return tuple(self._entries[k] for k in sorted(self._entries))

    def effect_classes(self) -> frozenset[EffectClass]:
        return frozenset(e.effect_class for e in self._entries.values())

    def __contains__(self, operation_id: object) -> bool:
        return operation_id in self._entries

    def __len__(self) -> int:
        return len(self._entries)


def _read(op: str, level: Level, desc: str, *, available: bool = True) -> CatalogEntry:
    return CatalogEntry(
        operation_id=op,
        effect_class=EffectClass.READ,
        min_level=level,
        requires_plan=False,
        reversible=True,
        available=available,
        description=desc,
    )


def _write(op: str, effect: EffectClass, desc: str, *, available: bool, reversible: bool = True) -> CatalogEntry:
    if effect not in WRITE_EFFECT_CLASSES:  # explicit check: asserts vanish under python -O
        raise ValueError(f"{op}: {effect} is not a write effect class")
    return CatalogEntry(
        operation_id=op,
        effect_class=effect,
        min_level=_MIN_LEVEL_FOR_EFFECT[effect],
        requires_plan=True,
        reversible=reversible,
        available=available,
        description=desc,
    )


DEFAULT_CATALOG = OperationCatalog(
    [
        _read("systems.list", Level.L0, "List systems granted to the operator"),
        _read("systems.describe", Level.L0, "Summary of one granted system"),
        _read("inventory.read", Level.L1, "Environments, modules, inputs, outputs and devices"),
        _read("keyevents.read", Level.L1, "Action list of key events"),
        _read("snapshot.take", Level.L1, "Full key-event snapshot"),
        _read("logs.read", Level.L1, "Platform logs (passive verification)", available=False),
        _read("report.read", Level.L1, "System report", available=False),
        _read("customization.read", Level.L1, "Keypad customization from the integrator portal", available=False),
        _write(
            "keyevent.actions.replace",
            EffectClass.CONFIG_WRITE,
            "Replace the whole action list of one key event (configuration only, never actuates)",
            available=True,
        ),
        _write("environment.create", EffectClass.REGISTRY_WRITE, "Create an environment (SP06)", available=False),
        _write("module.outputs.set", EffectClass.REGISTRY_WRITE, "Set module output functions (SP06)", available=False),
        _write("device.edit", EffectClass.REGISTRY_WRITE, "Edit device name/environment (SP06)", available=False),
        _write("irdevice.create", EffectClass.REGISTRY_WRITE, "Create an IR device (SP06)", available=False),
    ]
)
