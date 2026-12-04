"""Internal, transport-free BL-201 contract; not a V0 entry point."""

from __future__ import annotations

import json
from enum import IntEnum
from typing import Annotated, Literal, Never, Protocol

from pydantic import Field, StrictInt, ValidationError

from hermes_homemanager.connector.port import TargetRef
from hermes_homemanager.domain.canonical import MAX_SAFE_INTEGER, canonical_bytes
from hermes_homemanager.domain.system import SystemIdentity, SystemInventory
from hermes_homemanager.domain.types import FrozenModel, SchemaVersion
from hermes_homemanager.errors import ErrorCode, HhmError
from hermes_homemanager.fixtures import synthetic_identity

__all__ = ["dispatch"]

_MAX_FRAME_BYTES = 4096


class _Request(FrozenModel):
    jsonrpc: Literal["2.0"]
    id: Annotated[StrictInt, Field(ge=0, le=MAX_SAFE_INTEGER)]
    method: str
    params: object


class _InventoryParams(FrozenModel):
    schema_version: SchemaVersion
    project: Literal["system-a"]


class _RpcCode(IntEnum):
    PARSE_ERROR = -32700
    INVALID_REQUEST = -32600
    METHOD_NOT_FOUND = -32601
    INVALID_PARAMS = -32602
    INTERNAL_ERROR = -32603
    READ_FAILED = -32000


def _error(
    request_id: int | None,
    rpc: _RpcCode,
    code: ErrorCode | Literal["INTERNAL_ERROR", "TARGET_MISMATCH"],
    *,
    retryable: bool = False,
) -> bytes:
    error = {
        "code": rpc,
        "message": rpc.name.replace("_", " ").capitalize(),
        "data": {"code": code, "retryable": retryable},
    }
    return json.dumps({"jsonrpc": "2.0", "id": request_id, "error": error}).encode("utf-8")


class _InventoryReader(Protocol):
    """Read-only projection of ConnectorPort; never bind a real adapter here."""

    def identify(self, target: TargetRef) -> SystemIdentity: ...

    def inventory(self, target: TargetRef) -> SystemInventory: ...


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    obj: dict[str, object] = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate JSON key")
        obj[key] = value
    return obj


def _invalid_constant(_: str) -> Never:
    raise json.JSONDecodeError("not a JSON number", "", 0)


def dispatch(raw: bytes, reader: _InventoryReader) -> bytes:
    """Dispatch one fixture inventory read, in process, on a caller-bound simulator."""
    if type(raw) is not bytes or len(raw) > _MAX_FRAME_BYTES:
        return _error(None, _RpcCode.INVALID_REQUEST, ErrorCode.INVALID_REQUEST)
    try:
        obj = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_invalid_constant)
        # Validate the entire bounded frame against the core's Unicode, depth and numeric subset,
        # including unknown fields; do not normalize inputs or accept pre-parsed dictionaries.
        canonical_bytes(obj)
        request = _Request.model_validate(obj, strict=True)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return _error(None, _RpcCode.PARSE_ERROR, ErrorCode.INVALID_REQUEST)
    except (ValueError, RecursionError):
        return _error(None, _RpcCode.INVALID_REQUEST, ErrorCode.INVALID_REQUEST)
    if request.method != "inventory.read":
        return _error(request.id, _RpcCode.METHOD_NOT_FOUND, ErrorCode.UNKNOWN_OPERATION)
    try:
        _InventoryParams.model_validate(request.params, strict=True)
    except ValidationError:
        return _error(request.id, _RpcCode.INVALID_PARAMS, ErrorCode.INVALID_REQUEST)
    identity = synthetic_identity()
    target = TargetRef(system_code=identity.system_code)
    try:
        if reader.identify(target) != identity:
            return _error(request.id, _RpcCode.READ_FAILED, "TARGET_MISMATCH")
        inventory = reader.inventory(target)
        if inventory.system != identity:
            return _error(request.id, _RpcCode.READ_FAILED, "TARGET_MISMATCH")
        result = {"schema_version": 1, "inventory": inventory.model_dump(mode="json")}
        return json.dumps({"jsonrpc": "2.0", "id": request.id, "result": result}).encode("utf-8")
    except HhmError as exc:
        if not isinstance(exc.code, ErrorCode) or type(exc.retryable) is not bool:
            return _error(request.id, _RpcCode.INTERNAL_ERROR, "INTERNAL_ERROR")
        return _error(request.id, _RpcCode.READ_FAILED, exc.code, retryable=exc.retryable)
    except Exception:  # noqa: BLE001 - adapter diagnostics must not cross the boundary
        return _error(request.id, _RpcCode.INTERNAL_ERROR, "INTERNAL_ERROR")
