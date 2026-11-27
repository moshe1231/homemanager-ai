"""Auditoria append-only, minimizada e encadeada por hash (ADR-0011).

Contrato de entrada e de origem:

* ``append`` é uma API interna do broker, não um desserializador de requisições do cliente.
  O broker resolve identidades no próprio registro e seleciona eventos, decisões, motivos,
  estados, canais e operações a partir de constantes internas. Valores numéricos e booleanos
  também devem vir do estado do broker, nunca de campos arbitrários da requisição.
* Os únicos eventos atuais são ``policy_decision`` e ``session_start``. As demais enumerações
  usam os enums do domínio/política e ``operation_id`` usa o catálogo padrão fechado. Uma
  operação desconhecida é omitida do evento de negação, não copiada da requisição.
* Todos os campos de correlação, inclusive ``plan_hash`` e os campos ``*_digest``, exigem
  ``AuditDigest(value)``. O construtor calcula um digest com separação de domínio; não existe
  conversão que marque texto/hexadecimal externo como confiável. Hashes preexistentes são
  novamente resumidos. A mesma transformação mantém a correlação em eventos e consultas;
  o valor gravado não é o hash original do plano. O tipo não é prova de autenticação.
* ``ALLOWED_FIELDS`` descreve o schema serializado imutável. A escrita converte apenas digests
  calculados e usa a mesma validação de envelope/payload da verificação. Campos desconhecidos
  e valores recusados nunca são incluídos nos diagnósticos. Logs antigos com identificadores
  literais são inválidos e não são migrados nem reabertos automaticamente.

``verify`` valida tipos, vocabulários, forma canônica e encadeamento. Não pode reconstruir a
origem de um digest já serializado nem detectar uma reescrita integral sem âncora externa.
Isto é evidência de adulteração, não autenticação da origem nem isolamento contra código
Python hostil dentro do broker. SHA-256 sem chave não anonimiza entradas de baixa entropia.
O broker isolado e o controle de acesso ao arquivo continuam sendo a fronteira de confiança;
``head`` permite ancoragem externa (a implementação persistente pertence à SP02).
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any

from hermes_homemanager.audit.values import AuditDigest, AuditFieldError
from hermes_homemanager.domain.approval import ApprovalChannel, ApprovalStatus
from hermes_homemanager.domain.canonical import CanonicalizationError, canonical_bytes, sha256_hex
from hermes_homemanager.domain.effects import EffectClass
from hermes_homemanager.domain.execution import OperationStatus
from hermes_homemanager.policy.catalog import DEFAULT_CATALOG
from hermes_homemanager.policy.decide import DenyReason

__all__ = [
    "ALLOWED_FIELDS",
    "GENESIS",
    "AuditDigest",
    "AuditFieldError",
    "AuditLog",
    "VerificationResult",
    "verify",
]

GENESIS = "0" * 64

_HEX64 = re.compile(r"^[0-9a-f]{64}$")


def _is_hex(v: Any) -> bool:
    return isinstance(v, str) and bool(_HEX64.fullmatch(v))


def _vocabulary(values: frozenset[str]) -> Callable[[Any], bool]:
    return lambda value: isinstance(value, str) and value in values


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 2**53 - 1


def _is_bool(v: Any) -> bool:
    return isinstance(v, bool)


ALLOWED_FIELDS: Mapping[str, Callable[[Any], bool]] = MappingProxyType(
    {
        # envelope (set by the log itself)
        "seq": _is_int,
        "ts": _is_int,
        "prev": _is_hex,
        "hash": _is_hex,
        # event
        "event": _vocabulary(frozenset({"policy_decision", "session_start"})),
        "operator_id": _is_hex,
        "identity_digest": _is_hex,
        "channel": _vocabulary(frozenset(ApprovalChannel)),
        "system_digest": _is_hex,
        "operation_id": _vocabulary(frozenset(e.operation_id for e in DEFAULT_CATALOG.entries())),
        "effect_class": _vocabulary(frozenset(EffectClass)),
        "decision": _vocabulary(frozenset({"allow", "deny"})),
        "reason": _vocabulary(frozenset(DenyReason)),
        "plan_hash": _is_hex,
        "scope_digest": _is_hex,
        "approval_id": _is_hex,
        "execution_id": _is_hex,
        "op_id": _is_hex,
        "status": _vocabulary(frozenset((*OperationStatus, *ApprovalStatus))),
        "before_digest": _is_hex,
        "after_digest": _is_hex,
        "fencing_token": _is_int,
        "count": _is_int,
        "factor_ok": _is_bool,
    }
)

_ENVELOPE = ("seq", "ts", "prev", "hash")
_DIGEST_FIELDS = frozenset(
    {
        "operator_id",
        "identity_digest",
        "system_digest",
        "plan_hash",
        "scope_digest",
        "approval_id",
        "execution_id",
        "op_id",
        "before_digest",
        "after_digest",
    }
)


def _validate_event(fields: Mapping[str, Any]) -> dict[str, Any]:
    if "event" not in fields:
        raise AuditFieldError("missing 'event'")
    out: dict[str, Any] = {}
    for k, v in fields.items():
        if k in _ENVELOPE:
            raise AuditFieldError(f"field '{k}' is set by the log, not by callers")
        check = ALLOWED_FIELDS.get(k)
        if check is None:
            raise AuditFieldError("field is not allowed in the audit log")
        if not check(v):
            raise AuditFieldError(f"value of '{k}' has a disallowed shape")
        out[k] = v
    return out


def _validate_record(record: Mapping[str, Any]) -> None:
    """Valida o mesmo envelope e payload na escrita e na verificação."""
    for field in _ENVELOPE:
        if field not in record:
            raise AuditFieldError("missing envelope field")
        if not ALLOWED_FIELDS[field](record[field]):
            raise AuditFieldError("invalid envelope field")
    _validate_event({k: v for k, v in record.items() if k not in _ENVELOPE})


def _record_hash(record: Mapping[str, Any]) -> str:
    return sha256_hex({k: v for k, v in record.items() if k != "hash"})


@dataclass(frozen=True)
class VerificationResult:
    ok: bool
    records: int
    head: str
    error: str | None = None
    bad_seq: int | None = None


class AuditLog:
    """File-backed JSON-lines audit log. Single writer per file (the broker)."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._seq, self._head = self._scan_tail()

    def _scan_tail(self) -> tuple[int, str]:
        if not self.path.exists():
            return 0, GENESIS
        result = verify(self.path)
        if not result.ok:
            raise ValueError(f"refusing to append to a corrupted audit log: {result.error}")
        return result.records, result.head

    @property
    def head(self) -> str:
        return self._head

    def append(self, ts: int, **fields: Any) -> dict[str, Any]:
        event: dict[str, Any] = {}
        for field, value in fields.items():
            if field in _DIGEST_FIELDS:
                if type(value) is not AuditDigest:
                    raise AuditFieldError("correlation fields require a computed AuditDigest")
                event[field] = value.hexdigest
            else:
                event[field] = value
        event = _validate_event(event)
        record: dict[str, Any] = {"seq": self._seq + 1, "ts": ts, "prev": self._head, "hash": GENESIS, **event}
        _validate_record(record)
        record["hash"] = _record_hash(record)
        line = canonical_bytes(record) + b"\n"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            view = memoryview(line)
            while view:  # os.write may write fewer bytes than requested
                written = os.write(fd, view)
                view = view[written:]
            os.fsync(fd)
        finally:
            os.close(fd)
        self._seq += 1
        self._head = record["hash"]
        return record


def _iter_records(path: Path) -> Iterator[tuple[int, bytes]]:
    with path.open("rb") as fh:
        yield from enumerate(fh, 1)


def verify(path: Path, expected_head: str | None = None) -> VerificationResult:
    """Verify chain integrity. ``expected_head`` (anchored elsewhere) also detects truncation."""
    prev, count = GENESIS, 0
    for n, raw in _iter_records(path):
        try:
            record = json.loads(raw)
        except (ValueError, RecursionError):
            return VerificationResult(False, count, prev, f"line {n}: not valid JSON", n)
        if not isinstance(record, dict):
            return VerificationResult(False, count, prev, f"line {n}: not an object", n)
        try:
            _validate_record(record)
            encoded = canonical_bytes(record)
            computed_hash = _record_hash(record)
        except AuditFieldError as exc:
            return VerificationResult(False, count, prev, f"line {n}: {exc}", n)
        except CanonicalizationError:
            return VerificationResult(False, count, prev, f"line {n}: canonicalization failed", n)
        if encoded + b"\n" != raw:
            return VerificationResult(False, count, prev, f"line {n}: not in canonical form", n)
        if record["seq"] != n:
            return VerificationResult(False, count, prev, f"line {n}: sequence break", n)
        if record["prev"] != prev:
            return VerificationResult(False, count, prev, f"line {n}: chain break", n)
        if record["hash"] != computed_hash:
            return VerificationResult(False, count, prev, f"line {n}: record hash mismatch", n)
        prev, count = record["hash"], n
    if expected_head is not None and expected_head != prev:
        return VerificationResult(False, count, prev, "head does not match the anchored head (truncation?)", None)
    return VerificationResult(True, count, prev)
