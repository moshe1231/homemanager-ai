"""Valores de correlação calculados, sem conversão implícita de texto em dado confiável."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, final

from hermes_homemanager.domain.canonical import CanonicalizationError, sha256_hex


class AuditFieldError(ValueError):
    """Um campo ou valor foi recusado pelo contrato fechado de auditoria."""


@final
@dataclass(frozen=True, init=False, slots=True)
class AuditDigest:
    """Digest SHA-256 determinístico de um valor JSON canônico, com separação de domínio.

    O construtor SEMPRE calcula o digest, inclusive quando recebe um hash preexistente.
    Não há fábrica que aceite um hexadecimal como digest já confiável. O valor de origem
    não é retido. Recalcular a partir do mesmo identificador interno mantém a correlação
    entre eventos e reinícios, sem persistir seu texto literal no log.

    Isto minimiza dados, mas não autentica a origem nem anonimiza valores de baixa entropia.
    O broker deve resolver identidades no próprio registro e nunca usar este tipo como
    prova de autenticação/autorização. O tipo não isola código Python hostil no processo.
    """

    hexdigest: str

    def __init__(self, value: Any) -> None:
        try:
            digest = sha256_hex({"audit_digest_version": 1, "value": value})
        except CanonicalizationError:
            raise AuditFieldError("audit digest input cannot be canonicalized") from None
        object.__setattr__(self, "hexdigest", digest)
