"""Connector port: the single contract between the engine and a Home Manager platform (ADR-0007).

Adapters (simulator now; web adapter in SP03; official API if the vendor ever offers one)
implement :class:`ConnectorPort`. The contract test suite in ``tests/contract`` runs against
every adapter and is the definition of "behaves like the platform".

Rules every adapter must follow:

* only operations present in the catalog (``policy.catalog``) are implemented; an adapter has
  **no** method for commands, tests, scenes, IR sending, module identification or scans;
* ``write_key_event`` replaces the whole action list of exactly one key event and never
  touches any other key event;
* ``write_key_event`` checks the caller-supplied precondition (digest of the expected current
  list) right before writing and raises ``PRECONDITION_FAILED`` instead of overwriting;
* errors are :class:`~hermes_homemanager.errors.HhmError` with stable codes; messages are
  sanitized.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from hermes_homemanager.domain.snapshot import SystemSnapshot
from hermes_homemanager.domain.system import ActionList, KeyEvent, SystemIdentity, SystemInventory
from hermes_homemanager.domain.types import FrozenModel, Identifier, Sha256Hex

__all__ = ["CONNECTOR_CONTRACT_VERSION", "ConnectorPort", "TargetRef", "WriteResult"]

CONNECTOR_CONTRACT_VERSION = 1


class TargetRef(FrozenModel):
    """What a caller asks for. The adapter resolves it to a full :class:`SystemIdentity`."""

    system_code: Identifier


class WriteResult(FrozenModel):
    key: str
    before_digest: Sha256Hex
    after_digest: Sha256Hex


@runtime_checkable
class ConnectorPort(Protocol):
    contract_version: int

    def identify(self, target: TargetRef) -> SystemIdentity: ...

    def inventory(self, target: TargetRef) -> SystemInventory: ...

    def read_key_event(self, target: TargetRef, key_event: KeyEvent) -> ActionList: ...

    def snapshot(self, target: TargetRef) -> SystemSnapshot: ...

    def write_key_event(
        self,
        target: TargetRef,
        key_event: KeyEvent,
        actions: ActionList,
        *,
        expected_before_digest: str,
        fencing_token: int,
    ) -> WriteResult: ...
