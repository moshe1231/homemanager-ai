"""Effect classes and permission levels (ADR-0008, CAPABILITIES §1)."""

from __future__ import annotations

from enum import StrEnum

__all__ = ["FORBIDDEN_EFFECT_CLASSES", "WRITE_EFFECT_CLASSES", "EffectClass", "Level"]


class EffectClass(StrEnum):
    READ = "READ"
    CONFIG_WRITE = "CONFIG_WRITE"
    REGISTRY_WRITE = "REGISTRY_WRITE"
    ACTUATE = "ACTUATE"
    SYSTEM_CRITICAL = "SYSTEM_CRITICAL"
    COMMERCIAL = "COMMERCIAL"
    UNKNOWN = "UNKNOWN"


WRITE_EFFECT_CLASSES = frozenset({EffectClass.CONFIG_WRITE, EffectClass.REGISTRY_WRITE})
"""Effect classes that change platform state and therefore need a plan and an approval."""

FORBIDDEN_EFFECT_CLASSES = frozenset(
    {EffectClass.ACTUATE, EffectClass.SYSTEM_CRITICAL, EffectClass.COMMERCIAL, EffectClass.UNKNOWN}
)
"""Effect classes that can never appear in the operation catalog (L4 is not implemented)."""


class Level(StrEnum):
    """Permission levels. L1 includes L0; L2, L3 and L4 are independent grants that each also need L1."""

    L0 = "L0"
    L1 = "L1"
    L2 = "L2"
    L3 = "L3"
    L4 = "L4"
