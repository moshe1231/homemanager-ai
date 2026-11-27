"""Shared constrained types for the domain model.

Free text that originates from the platform (device and environment names) is
modelled as :data:`DisplayName`: it is *data*, never instructions, and it is never
written to the audit log (ADR-0011).
"""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StringConstraints

__all__ = [
    "ActionCode",
    "DisplayName",
    "EpochSeconds",
    "FrozenModel",
    "HttpsOrigin",
    "Identifier",
    "PositiveInt",
    "SchemaVersion",
    "Sha256Hex",
]

Identifier = Annotated[str, StringConstraints(strict=True, pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")]
"""Stable machine identifier (systems, modules, devices, operators, plans)."""

Sha256Hex = Annotated[str, StringConstraints(strict=True, pattern=r"^[0-9a-f]{64}$")]

ActionCode = Annotated[str, StringConstraints(strict=True, pattern=r"^[A-Z0-9][A-Z0-9_.;:-]{0,63}$")]
"""Platform action code for a device (opaque to the engine; validated against the device's allowed actions)."""

DisplayName = Annotated[str, StringConstraints(strict=True, min_length=1, max_length=120)]

HttpsOrigin = Annotated[
    str,
    StringConstraints(
        strict=True, pattern=r"^https://[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)*(:[0-9]{1,5})?$"
    ),
]
"""Exact HTTPS origin. Plain HTTP is not representable on purpose (SECURITY §2)."""

SchemaVersion = Annotated[StrictInt, Field(ge=1, le=1)]
"""Only v1 is supported. Reject unknown versions and coercions (bool, string, float)."""

EpochSeconds = Annotated[StrictInt, "unix epoch seconds (UTC)"]
PositiveInt = Annotated[StrictInt, "positive integer"]


class FrozenModel(BaseModel):
    """Immutable model that rejects unknown fields."""

    model_config = ConfigDict(frozen=True, extra="forbid", validate_default=True)
