"""Stable error codes shared by every surface (ARCHITECTURE §4.2).

Codes are part of the public contract: never rename or reuse one. Messages attached
to errors must already be sanitized (no URLs, credentials, HTML or real identifiers).
"""

from __future__ import annotations

from enum import StrEnum

__all__ = ["ErrorCode", "HhmError"]


class ErrorCode(StrEnum):
    POLICY_DENIED = "POLICY_DENIED"
    APPROVAL_REQUIRED = "APPROVAL_REQUIRED"
    APPROVAL_INVALID = "APPROVAL_INVALID"
    PLAN_CHANGED = "PLAN_CHANGED"
    PRECONDITION_FAILED = "PRECONDITION_FAILED"
    LOCKED = "LOCKED"
    STALE_FENCING_TOKEN = "STALE_FENCING_TOKEN"  # noqa: S105 - error code name, not a secret  # nosec B105
    SESSION_EXPIRED = "SESSION_EXPIRED"
    CREDENTIAL_INVALID = "CREDENTIAL_INVALID"
    INTERFACE_CHANGED = "INTERFACE_CHANGED"
    UNKNOWN_OPERATION = "UNKNOWN_OPERATION"
    NOT_FOUND = "NOT_FOUND"
    INVALID_REQUEST = "INVALID_REQUEST"
    TRANSIENT = "TRANSIENT"


class HhmError(Exception):
    """Structured error with a stable code and a sanitized message."""

    def __init__(self, code: ErrorCode, message: str, *, retryable: bool = False) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.retryable = retryable
