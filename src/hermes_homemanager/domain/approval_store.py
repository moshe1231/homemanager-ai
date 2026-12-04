"""Trusted-side SQLite approval ledger (one slice of ADR-0014; no production gate).

Only L2, local_cli and one RFC 6238 key per pre-enrolled os_user identity are supported.
The isolated backend, NOT a request, supplies the operator/identity/key binding, clock,
canonical plan and database path. Expiry requires an accurate trusted wall clock. The
backend must own the local directory, database and journal
under an OS identity inaccessible to the agent. An agent-controlled database proves nothing.
Do not delete rows or restore an old copy: the identity's indexed counter history is its
replay floor. This is not rollback-resistant storage.

Independent enrollment (unique keys, no aliases across identities), factor custody, a
rate-limited masked operator prompt and canonical display from trusted plan storage are
prerequisites, not implemented here. TOTP proves a time step, not a signature of the plan;
the backend must issue for the exact plan it displayed. No login, agent entry point, policy
grant, executor or central access. A committed consumption is not proof a write took place.
An execution that crashes after consuming cannot consume again. Neither a record nor its
handles confer execution authority on the agent.
"""

from __future__ import annotations

import hmac
import secrets
import sqlite3
import time
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from pathlib import Path

from pydantic import TypeAdapter

from hermes_homemanager.domain.approval import ApprovalChannel, ApprovalFactor, ApprovalRecord, OperatorIdentity
from hermes_homemanager.domain.canonical import canonical_json
from hermes_homemanager.domain.effects import Level
from hermes_homemanager.domain.plan import ProgrammingPlan
from hermes_homemanager.domain.types import Identifier, Sha256Hex

_IDENTIFIER = TypeAdapter[str](Identifier)
_DIGEST = TypeAdapter[str](Sha256Hex)


class ApprovalDenied(ValueError):
    """No new approval or consumption was committed."""


@contextmanager
def _transaction(path: Path) -> Iterator[sqlite3.Connection]:
    # Never silently recreate a missing ledger. Take the writer lock BEFORE sampling time.
    uri = path.as_uri() + "?mode=rw"
    with closing(sqlite3.connect(uri, uri=True, isolation_level=None)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA synchronous=FULL")
        db.execute("BEGIN IMMEDIATE")
        yield db


def create_store(path: Path) -> None:
    """Create once in a pre-protected local directory. Refuse to reset an existing ledger."""
    path = path.absolute()
    path.touch(mode=0o600, exist_ok=False)
    with _transaction(path) as db:
        db.execute("""CREATE TABLE approvals (
            approval_id TEXT PRIMARY KEY NOT NULL, nonce TEXT UNIQUE NOT NULL,
            operator_id TEXT NOT NULL, identity TEXT NOT NULL, factor_counter INTEGER NOT NULL,
            plan_hash TEXT NOT NULL, scope_digest TEXT NOT NULL, system_digest TEXT NOT NULL,
            reference_snapshot_digest TEXT NOT NULL, level TEXT NOT NULL,
            issued_at INTEGER NOT NULL, expires_at INTEGER NOT NULL,
            status TEXT NOT NULL, consumed_by TEXT, UNIQUE(identity, factor_counter))""")
        db.execute("CREATE INDEX pending_plan ON approvals(operator_id, plan_hash) WHERE status = 'pending'")


def _clock() -> int:
    return int(time.time())


def _verify(key: bytes, counter: int, response: str) -> None:
    # Fixed profile: T0=0, 30 seconds, SHA-256, eight ASCII digits, no skew window.
    if not isinstance(response, str) or len(response) != 8 or not response.isascii() or not response.isdecimal():
        raise ApprovalDenied("factor denied")
    mac = hmac.digest(key, counter.to_bytes(8, "big"), "sha256")
    offset = mac[-1] & 15
    truncated = int.from_bytes(mac[offset : offset + 4], "big") & 0x7FFF_FFFF
    if not hmac.compare_digest(response, f"{truncated % 100_000_000:08d}"):
        raise ApprovalDenied("factor denied")


class ApprovalStore:
    """Principal-bound backend library. Constructor arguments are trusted provisioning only."""

    def __init__(
        self,
        path: Path,
        *,
        operator_id: Identifier,
        identity: OperatorIdentity,
        totp_key: bytes,
        clock: Callable[[], int] = _clock,
    ) -> None:
        if identity.kind != "os_user" or not isinstance(totp_key, bytes) or len(totp_key) != 32:
            raise ValueError("requires a local operator and a provisioned SHA-256 key")
        self._path = path.absolute()
        self._operator = _IDENTIFIER.validate_python(operator_id)
        self._identity = identity
        self._principal = canonical_json(identity.model_dump(mode="json"))
        self._key = totp_key
        self._clock = clock

    def issue(self, plan: ProgrammingPlan, *, response: str) -> ApprovalRecord:
        """Verify in memory; advance the floor and replace any pending approval in one commit."""
        if plan.level is not Level.L2:
            raise ApprovalDenied("only L2 plans supported")
        with _transaction(self._path) as db:
            now = self._clock()
            counter = now // 30
            _verify(self._key, counter, response)
            if (
                db.execute(
                    "SELECT 1 FROM approvals WHERE identity = ? AND factor_counter >= ? LIMIT 1",
                    (self._principal, counter),
                ).fetchone()
                is not None
            ):
                raise ApprovalDenied("factor denied")
            record = ApprovalRecord(
                approval_id=secrets.token_hex(16),
                nonce=secrets.token_hex(32),
                operator_id=self._operator,
                identity=self._identity,
                channel=ApprovalChannel.LOCAL_CLI,
                factor=ApprovalFactor.TOTP,
                factor_counter=counter,
                plan_hash=plan.plan_hash,
                scope_digest=plan.scope_digest,
                system_digest=plan.target.digest,
                reference_snapshot_digest=plan.reference_snapshot_digest,
                level=plan.level,
                issued_at=now,
                expires_at=now + plan.requested_validity_s,
            )
            db.execute(
                """UPDATE approvals SET status = 'revoked'
                          WHERE operator_id = ? AND plan_hash = ? AND status = 'pending'""",
                (record.operator_id, record.plan_hash),
            )
            db.execute(
                """INSERT INTO approvals (approval_id, nonce, operator_id, identity, factor_counter,
                          plan_hash, scope_digest, system_digest, reference_snapshot_digest, level,
                          issued_at, expires_at, status) VALUES (:approval_id, :nonce, :operator_id, :identity,
                          :factor_counter, :plan_hash, :scope_digest, :system_digest, :reference_snapshot_digest,
                          :level, :issued_at, :expires_at, :status)""",
                {**record.model_dump(mode="json"), "identity": self._principal},
            )
        return record

    def consume(
        self, plan: ProgrammingPlan, *, approval_id: Identifier, nonce: Sha256Hex, execution_id: Identifier
    ) -> ApprovalRecord:
        """Compare against the backend's execution context; never accept a client record."""
        with _transaction(self._path) as db:
            # Enforce the domain types before SQLite's TEXT affinity can coerce numbers.
            bindings = (
                _IDENTIFIER.validate_python(execution_id),
                _IDENTIFIER.validate_python(approval_id),
                _DIGEST.validate_python(nonce),
                self._operator,
                self._principal,
                plan.plan_hash,
                plan.scope_digest,
                plan.target.digest,
                plan.reference_snapshot_digest,
                plan.level,
            )
            now = self._clock()
            changed = db.execute(
                """UPDATE approvals SET status = 'consumed', consumed_by = ?
                WHERE status = 'pending' AND approval_id = ? AND nonce = ? AND operator_id = ? AND identity = ?
                AND plan_hash = ? AND scope_digest = ? AND system_digest = ? AND reference_snapshot_digest = ?
                AND level = ? AND issued_at <= ? AND expires_at > ?""",
                (*bindings, now, now),
            )
            if changed.rowcount != 1:
                raise ApprovalDenied("approval not consumable")
            row = db.execute("SELECT * FROM approvals WHERE approval_id = ?", (approval_id,)).fetchone()
            # The only representable channel/factor in this ledger is local_cli/TOTP.
            record = ApprovalRecord.model_validate(
                {
                    **dict(row),
                    "identity": self._identity,
                    "channel": ApprovalChannel.LOCAL_CLI,
                    "factor": ApprovalFactor.TOTP,
                }
            )
        return record
