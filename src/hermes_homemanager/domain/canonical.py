"""Canonical JSON serialization and hashing (ADR-0005).

The canonical form is a strict subset of RFC 8785 (JCS) chosen so that it can be
implemented in a few auditable lines and produce identical bytes everywhere:

* values allowed: ``None``, ``bool``, ``int``, ``str``, ``list``/``tuple``, ``dict`` with
  ``str`` keys. **Floats are rejected** (the plan schema uses integers for percentages
  and durations), which removes the hardest part of JCS number formatting;
* integers must fit in the IEEE-754 safe range (|n| <= 2**53 - 1) so that any JSON
  consumer reads them back exactly;
* strings must be valid Unicode without lone surrogates; they are serialized with
  :func:`json.dumps` escaping (``ensure_ascii=False``), which matches JCS for this subset;
* object keys are sorted by their UTF-16 code units, as JCS requires;
* no insignificant whitespace; UTF-8 output.

``canonical_bytes`` raises :class:`CanonicalizationError` for anything outside the subset
instead of guessing, so a plan that cannot be canonicalized cannot be approved.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Any

__all__ = [
    "MAX_SAFE_INTEGER",
    "CanonicalizationError",
    "canonical_bytes",
    "canonical_json",
    "sha256_hex",
    "short_hash",
]

MAX_SAFE_INTEGER = 2**53 - 1
_MAX_DEPTH = 64


class CanonicalizationError(ValueError):
    """Raised when a value is outside the canonical JSON subset."""


def _utf16_key(key: str) -> list[int]:
    data = key.encode("utf-16-be")
    return [int.from_bytes(data[i : i + 2], "big") for i in range(0, len(data), 2)]


def _check_str(value: str, where: str) -> None:
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as exc:  # lone surrogates
        raise CanonicalizationError(f"invalid unicode string at {where}") from exc


def _encode(value: Any, out: list[str], where: str, depth: int) -> None:
    if depth > _MAX_DEPTH:
        raise CanonicalizationError(f"nesting deeper than {_MAX_DEPTH} at {where}")
    if value is None:
        out.append("null")
    elif value is True:
        out.append("true")
    elif value is False:
        out.append("false")
    elif isinstance(value, int):
        if abs(value) > MAX_SAFE_INTEGER:
            raise CanonicalizationError(f"integer outside the safe range at {where}")
        out.append(str(int(value)))
    elif isinstance(value, float):
        raise CanonicalizationError(f"floating point numbers are not allowed (at {where})")
    elif isinstance(value, str):
        _check_str(value, where)
        out.append(json.dumps(value, ensure_ascii=False))
    elif isinstance(value, Mapping):
        keys = list(value.keys())
        for k in keys:
            if not isinstance(k, str):
                raise CanonicalizationError(f"non-string object key at {where}")
            _check_str(k, where)
        out.append("{")
        for i, k in enumerate(sorted(keys, key=_utf16_key)):
            if i:
                out.append(",")
            out.append(json.dumps(k, ensure_ascii=False))
            out.append(":")
            _encode(value[k], out, f"{where}.{k}", depth + 1)
        out.append("}")
    elif isinstance(value, Sequence) and not isinstance(value, (bytes, bytearray, memoryview)):
        out.append("[")
        for i, item in enumerate(value):
            if i:
                out.append(",")
            _encode(item, out, f"{where}[{i}]", depth + 1)
        out.append("]")
    else:
        raise CanonicalizationError(f"unsupported type {type(value).__name__} at {where}")


def canonical_json(value: Any) -> str:
    """Return the canonical JSON text of ``value``."""
    out: list[str] = []
    _encode(value, out, "$", 0)
    return "".join(out)


def canonical_bytes(value: Any) -> bytes:
    """Return the canonical UTF-8 bytes of ``value``."""
    return canonical_json(value).encode("utf-8")


def sha256_hex(value: Any) -> str:
    """SHA-256 (hex) of the canonical bytes of ``value``."""
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def short_hash(full_hash: str, length: int = 8) -> str:
    """Short display form of a hex hash. Display only: never used to look anything up alone."""
    if length < 8 or length > len(full_hash):
        raise ValueError("short hash length must be between 8 and the full hash length")
    return full_hash[:length]
