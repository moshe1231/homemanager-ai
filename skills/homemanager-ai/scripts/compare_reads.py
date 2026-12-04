"""Conferência offline de leituras do DOM de uma única tabela visível do portal.

inventory ANTES.json imprime apenas contagens e SHA-256 dos bytes exatos do
arquivo (inclusive espaços e quebra de linha). Não coleta nem autentica o DOM:
forneça a captura direta, não CSV, transcrição ou resultados de uma simulação.

Exemplo fictício de captura JSON UTF-8; todos os campos são obrigatórios,
sem campos adicionais ou nomes repetidos:
{"schema":1,"source":"visible-table","origin":"https://portal.example",
 "target":"Tabela A","columns":["Entrada","Evento","Texto"],
 "rows":[["A","clique","Off"]],"captured_at":"2024-01-01T10:00:00.000Z",
 "capture_id":"60c533d9-0e25-4933-930e-31f816917f38"}

origin: origem HTTPS serializada, não URL de página; host DNS ASCII minúsculo
(sem ponto final), IPv4 ou IPv6 canônico, porta não padrão opcional. target é
a evidência textual lida para o alvo, não um seletor a executar. Cabeçalhos
não vazios e únicos; células são texto literal (inclusive ""). UUID v4 e
instante UTC válido com três dígitos de milissegundos identificam cada leitura.

Uso (a partir deste diretório):
  python3 compare_reads.py inventory antes.json
  python3 compare_reads.py compare antes.json depois.json plano.json

Plano local, também exato; substitua <sha256> pelos 64 dígitos hexadecimais
minúsculos de inventory antes.json antes de comparar:
{"schema":1,"before_sha256":"<sha256>","key_columns":["Entrada","Evento"],
 "changes":[{"key":["A","clique"],"column":"Texto","before":"Off","after":"On"}]}

Escolha colunas de identidade estáveis: a tupla na ordem de key_columns deve
ser única em cada leitura e não conter partes em branco. Cada mudança nomeia
uma única célula existente fora da chave, uma única vez. No exemplo, o depois
deve mostrar "On" nessa célula; todo o restante precisa permanecer idêntico.
changes vazio confere só preservação. Não há criação/exclusão implícita. Os
cabeçalhos, inclusive sua ordem, devem coincidir. A ordem visual das linhas
não identifica registros. O comparador não reordena ações dentro do texto.

Saída 0: inventário ou correspondência apenas das células visíveis. Saída 1:
divergência (contagens sem valores). Saída 2: evidência/plano/uso inválido.
Nada se conclui sobre uma linha/coluna ausente, ordem de execução de ações,
evento complementar, ACL, outras tabelas ou efeitos físicos. Um resultado não
é aprovação, permissão do agente nem prova de autoria/proveniência. Sem rede,
escrita em arquivo, aplicação do plano, simulação ou execução de ações.

Limites por documento: 2 MiB UTF-8; por captura: 128 colunas, 10.000 linhas,
250.000 células; por texto livre: 8.192 caracteres; por plano: 1.000 mudanças.
"""

import hashlib
import ipaddress
import json
import os
import re
import stat
import sys
from datetime import datetime

MAX_BYTES = 2 * 1024 * 1024
MAX_COLUMNS = 128
MAX_ROWS = 10000
MAX_CELLS = 250000
MAX_TEXT = 8192
MAX_CHANGES = 1000
SOURCE = "visible-table"
CAPTURE_FIELDS = {"schema", "source", "origin", "target", "columns", "rows", "captured_at", "capture_id"}
TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T(?:[01][0-9]|2[0-3]):[0-9]{2}:[0-9]{2}\.[0-9]{3}Z")
UUID4 = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}", re.I | re.ASCII)
ORIGIN = re.compile(r"https://(\[[0-9a-f:]+\]|[a-z0-9.-]{1,253})(?::(0|[1-9][0-9]{0,4}))?")
LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
SURROGATE = re.compile(r"[\ud800-\udfff]")


class Invalid(Exception):
    """Only fixed, public diagnostics belong here."""


def require(condition, message):
    if not condition:
        raise Invalid(message)


def unique_fields(pairs):
    obj = {}
    for name, value in pairs:
        require(name not in obj, "duplicate JSON field")
        obj[name] = value
    return obj


def bad_number(_):
    raise Invalid("unexpected JSON number")


def schema_integer(literal):
    # The only number in either schema is 1. Never convert unbounded integers.
    require(literal == "1", "unexpected JSON integer")
    return 1


def nonblocking_read(path, flags):
    return os.open(path, flags | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0))


def read_document(path):
    try:
        with open(path, "rb", opener=nonblocking_read) as stream:
            info = os.fstat(stream.fileno())
            require(stat.S_ISREG(info.st_mode), "expected a regular local file")
            require(info.st_size <= MAX_BYTES, "file too large")
            raw = stream.read(MAX_BYTES + 1)
    except (OSError, ValueError):
        raise Invalid("cannot read local file") from None
    require(len(raw) <= MAX_BYTES, "file too large")
    try:
        value = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=unique_fields,
            parse_constant=bad_number,
            parse_float=bad_number,
            parse_int=schema_integer,
        )
    except (UnicodeError, json.JSONDecodeError, RecursionError):
        raise Invalid("invalid UTF-8 JSON") from None
    return value, hashlib.sha256(raw).hexdigest()


def text(value, *, nonblank=False):
    return (
        isinstance(value, str)
        and len(value) <= MAX_TEXT
        and not SURROGATE.search(value)
        and (not nonblank or bool(value.strip()))
    )


def exact_fields(obj, fields):
    require(isinstance(obj, dict) and obj.keys() == fields, "unexpected object shape")


def valid_origin(value):
    if not isinstance(value, str) or len(value) > 270:
        return False
    match = ORIGIN.fullmatch(value)
    if not match:
        return False
    host, port = match.groups()
    if port and (port == "443" or int(port) > 65535):
        return False
    try:
        if host.startswith("["):
            addr = ipaddress.IPv6Address(host[1:-1])
            if addr.ipv4_mapped is not None:
                # DOM origins use hex groups even for IPv4-mapped addresses;
                # ipaddress.compressed renders dotted decimal on some Pythons.
                v4 = int(addr.ipv4_mapped)
                return host == f"[::ffff:{v4 >> 16:x}:{v4 & 0xFFFF:x}]"
            return addr.compressed == host[1:-1]
        labels = host.split(".")
        if re.fullmatch(r"[0-9]+|0x[0-9a-f]*", labels[-1]):
            # Do not accept alternate spellings the browser treats as IPv4.
            return str(ipaddress.IPv4Address(host)) == host
        return all(LABEL.fullmatch(label) for label in labels)
    except ValueError:
        return False


def validate_capture(doc):
    exact_fields(doc, CAPTURE_FIELDS)
    require(type(doc["schema"]) is int and doc["schema"] == 1 and doc["source"] == SOURCE, "unsupported capture format")
    require(valid_origin(doc["origin"]), "invalid HTTPS origin")
    require(text(doc["target"], nonblank=True), "missing or invalid target evidence")
    timestamp = doc["captured_at"]
    require(isinstance(timestamp, str) and TIME.fullmatch(timestamp), "invalid capture time")
    try:
        datetime.fromisoformat(timestamp[:-1])
    except ValueError:
        raise Invalid("invalid capture time") from None
    require(isinstance(doc["capture_id"], str) and UUID4.fullmatch(doc["capture_id"]), "invalid capture UUID")
    columns, rows = doc["columns"], doc["rows"]
    require(
        isinstance(columns, list)
        and 0 < len(columns) <= MAX_COLUMNS
        and all(text(c, nonblank=True) for c in columns)
        and len(set(columns)) == len(columns),
        "invalid or duplicate columns",
    )
    require(
        isinstance(rows, list) and len(rows) <= MAX_ROWS and len(rows) * len(columns) <= MAX_CELLS, "invalid table size"
    )
    seen = set()
    for row in rows:
        require(isinstance(row, list) and len(row) == len(columns) and all(text(c) for c in row), "invalid row")
        cells = tuple(row)
        require(cells not in seen, "duplicate row")
        seen.add(cells)


def read_capture(path):
    doc, digest = read_document(path)
    validate_capture(doc)
    return doc, digest


def index_rows(rows, indices):
    indexed = {}
    for row in rows:
        key = tuple(row[i] for i in indices)
        require(all(part.strip() for part in key), "blank row identity")
        require(key not in indexed, "ambiguous row identity")
        indexed[key] = row
    return indexed


def checked_changes(changes, original, positions, keys):
    require(isinstance(changes, list) and len(changes) <= MAX_CHANGES, "invalid changes list")
    by_row = {}
    for change in changes:
        exact_fields(change, {"key", "column", "before", "after"})
        parts, col = change["key"], change["column"]
        require(
            isinstance(parts, list) and len(parts) == len(keys) and all(text(part, nonblank=True) for part in parts),
            "invalid target key",
        )
        key = tuple(parts)
        require(key in original, "target row not observed")
        require(text(col, nonblank=True) and col in positions and col not in keys, "invalid target column")
        i = positions[col]
        require(text(change["before"]) and text(change["after"]), "invalid cell expectation")
        require(original[key][i] == change["before"], "precondition mismatch")
        require(change["before"] != change["after"], "expected a change")
        edits = by_row.setdefault(key, {})
        require(i not in edits, "duplicate target cell")
        edits[i] = change["after"]
    return by_row


def compare(before_path, after_path, plan_path):
    before, digest = read_capture(before_path)
    plan, _ = read_document(plan_path)
    exact_fields(plan, {"schema", "before_sha256", "key_columns", "changes"})
    require(type(plan["schema"]) is int and plan["schema"] == 1, "unsupported plan format")
    require(plan["before_sha256"] == digest, "baseline digest mismatch")
    positions = {col: i for i, col in enumerate(before["columns"])}
    keys = plan["key_columns"]
    require(
        isinstance(keys, list)
        and 0 < len(keys) <= len(positions)
        and all(text(k, nonblank=True) and k in positions for k in keys)
        and len(set(keys)) == len(keys),
        "invalid key columns",
    )
    indices = [positions[k] for k in keys]
    original = index_rows(before["rows"], indices)
    require(original, "no baseline rows observed")
    edits = checked_changes(plan["changes"], original, positions, keys)

    after, _ = read_capture(after_path)
    require(
        all(before[k] == after[k] for k in ("origin", "target", "columns")),
        "different origin, target evidence or headers",
    )
    require(before["capture_id"].lower() != after["capture_id"].lower(), "repeated capture")
    # Fixed-width validated UTC timestamps sort chronologically as strings.
    require(before["captured_at"] < after["captured_at"], "after must be strictly later")
    observed = index_rows(after["rows"], indices)
    if original.keys() != observed.keys():
        return {
            "scope": SOURCE,
            "status": "drift",
            "missing_rows": len(original.keys() - observed),
            "added_rows": len(observed.keys() - original),
        }

    wrong = unexpected = 0
    for key, row in original.items():
        expected = edits.get(key, {})
        for i, actual in enumerate(observed[key]):
            if i in expected:
                wrong += actual != expected[i]
            else:
                unexpected += actual != row[i]
    if wrong or unexpected:
        return {"scope": SOURCE, "status": "drift", "wrong_planned_cells": wrong, "unexpected_cells": unexpected}
    planned = len(plan["changes"])
    return {
        "scope": SOURCE,
        "status": "match",
        "planned_cells": planned,
        "preserved_cells": len(original) * len(positions) - planned,
    }


def main(argv):
    try:
        if argv in (["--help"], ["-h"]):
            print(__doc__)
            return 0
        if len(argv) == 2 and argv[0] == "inventory":
            doc, digest = read_capture(argv[1])
            report = {"scope": SOURCE, "rows": len(doc["rows"]), "columns": len(doc["columns"]), "sha256": digest}
        elif len(argv) == 4 and argv[0] == "compare":
            report = compare(*argv[1:])
        else:
            raise Invalid("usage: compare_reads.py inventory FILE | compare BEFORE AFTER PLAN")
    except Invalid as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(report, sort_keys=True))
    return 1 if report.get("status") == "drift" else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
