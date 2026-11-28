"""Standalone CLI for the offline synthetic preview. No executor or file arguments."""

from __future__ import annotations

import json
import math
import sys
from collections.abc import Sequence
from contextlib import suppress
from dataclasses import dataclass
from typing import Any, Never, TextIO

from hermes_homemanager import __version__
from hermes_homemanager.domain.canonical import sha256_hex

PROJECT = "system-a"
SCHEMA_VERSION = 1
MAX_INPUT_BYTES = 256 * 1024
_MAX_DEPTH = 64
_PUBLIC_ENGINE_CODES = {
    "AMBIGUOUS_INTENT",
    "AMBIGUOUS_TARGET",
    "INVALID_ACTION",
    "INVALID_INTENT",
    "INVALID_PLAN",
    "NO_CHANGES",
    "TARGET_MISMATCH",
    "UNKNOWN_PROJECT",
    "UNRESOLVED_POSITION",
    "UNSAFE_TARGET",
}
_COMMANDS = {
    "doctor": ("Diagnóstico", ("valid",)),
    "inventory": ("Inventário", ("inventory",)),
    "analyze": ("Análise", ("findings", "explanations")),
    "plan": ("Plano", ("plan", "hash", "exclusions", "explanations", "operation_summaries")),
    "validate": ("Validação", ("valid", "hash")),
    "hash": ("Hash do plano", ("hash",)),
    "diff": ("Diferenças previstas", ("diff",)),
    "export": ("Exportação", ()),
    "report": ("Relatório", ("report",)),
}

_HELP = """Uso: homemanager-ai COMANDO [--project system-a] [--json] [--intent -]
     homemanager-ai validate --plan - [--project system-a] [--json]
     homemanager-ai --help | --version

Comandos: doctor, inventory, analyze, plan, validate, hash, diff, export, report.
Somente prévia local do projeto sintético system-a, sem execução ou credenciais.
--intent - lê um objeto JSON da entrada padrão; sem a opção, usa a intenção de demonstração.
export emite JSON somente na saída padrão. Para conferir o documento exportado:
  homemanager-ai export --project system-a | homemanager-ai validate --project system-a --plan -
Entrada: um objeto UTF-8 de até 256 KiB, sem chaves repetidas, no máximo 64 níveis;
números somente inteiros no intervalo seguro de JSON (de -(2^53-1) a 2^53-1).
Sem --plan -, validate verifica uma prévia nova. O hash não autoriza operações.
Saída: 0 = sucesso, 1 = falha interna, 2 = entrada recusada, 3 = plano inválido ou divergente."""


class CliError(ValueError):
    def __init__(self, code: str, status: int = 2, *, assessment: dict[str, Any] | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.status = status
        self.assessment = assessment


@dataclass(frozen=True)
class Options:
    command: str
    flags: set[str]


def _parse(args: Sequence[str]) -> Options:
    """Closed grammar: no abbreviations, repeated selectors, @files or implicit inputs."""
    arguments = iter(args)
    flags: set[str] = set()
    command = ""
    for arg in arguments:
        if arg in _COMMANDS and not command:
            command = arg
            continue
        if arg in flags:
            raise CliError("INVALID_ARGUMENTS")
        if arg == "--project":
            if next(arguments, None) != PROJECT:
                raise CliError("INVALID_PROJECT")
        elif arg in {"--intent", "--plan"}:
            if next(arguments, None) != "-":
                raise CliError("STDIN_ONLY")
        elif arg not in {"--json", "--help", "--version"}:
            raise CliError("INVALID_ARGUMENTS")
        flags.add(arg)
    if "--plan" in flags and (command != "validate" or "--intent" in flags):
        raise CliError("INVALID_ARGUMENTS")
    if "--version" in flags and (command or flags - {"--version", "--json"}):
        raise CliError("INVALID_ARGUMENTS")
    if not command and not flags.intersection({"--help", "--version"}):
        raise CliError("INVALID_ARGUMENTS")
    return Options(command, flags)


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, value in pairs:
        if key in obj:
            raise CliError("DUPLICATE_KEY")
        obj[key] = value
    return obj


def _integer(text: str) -> int:
    if len(text.lstrip("-")) > 16 or abs(value := int(text)) > 2**53 - 1:
        raise CliError("NUMBER_OUT_OF_RANGE")
    return value


def _not_integer(text: str) -> Never:
    raise CliError("NON_INTEGER_NUMBER" if math.isfinite(float(text)) else "NON_FINITE_NUMBER")


def _check_tree(value: object, depth: int = 0) -> None:
    if depth > _MAX_DEPTH:
        raise CliError("INPUT_TOO_DEEP")
    if isinstance(value, dict):
        for key, item in value.items():
            key.encode("utf-8")  # reject escaped lone surrogates too
            _check_tree(item, depth + 1)
    elif isinstance(value, list):
        for item in value:
            _check_tree(item, depth + 1)
    elif isinstance(value, str):
        value.encode("utf-8")


def _read_object(*, exported_plan: bool = False) -> dict[str, Any]:
    try:
        raw = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
        if len(raw) > MAX_INPUT_BYTES:
            raise CliError("INPUT_TOO_LARGE")
        obj = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_unique,
            parse_constant=_not_integer,
            parse_int=_integer,
            parse_float=_not_integer,
        )
        _check_tree(obj)
    except RecursionError:
        raise CliError("INPUT_TOO_DEEP") from None
    except (json.JSONDecodeError, UnicodeError):
        raise CliError("INVALID_JSON") from None
    except OSError:
        raise CliError("STDIN_UNAVAILABLE", 1) from None
    if not isinstance(obj, dict):
        if exported_plan:
            raise CliError("PLAN_MISMATCH", 3)
        raise CliError("INVALID_DOCUMENT")
    return obj


def _build(intent: object, *, replay: bool) -> dict[str, Any]:
    # Lazy import keeps help/version independent of the engine; no fallback backend.
    try:
        from hermes_homemanager.preview import PreviewError, build_preview  # noqa: PLC0415
    except ImportError:
        raise CliError("PREVIEW_UNAVAILABLE", 1) from None
    try:
        return build_preview(project=PROJECT, intent=intent)
    except PreviewError as exc:
        # Never print engine messages (which may include user-supplied values).
        code = exc.code if exc.code in _PUBLIC_ENGINE_CODES else "PREVIEW_REJECTED"
        if exc.internal:
            raise CliError(code, 1) from None
        if replay:
            raise CliError("PLAN_MISMATCH", 3) from None
        raise CliError(code) from None


def _envelope(**payload: object) -> dict[str, Any]:
    return {"schema_version": SCHEMA_VERSION, "ok": True, **payload}


def _wire(doc: object) -> str:
    # Compare serialized JSON, not Python containers (True == 1 in Python).
    return json.dumps(doc, ensure_ascii=True, allow_nan=False, sort_keys=True, separators=(",", ":"))


def _export(preview: dict[str, Any]) -> dict[str, Any]:
    plan = preview["plan"]
    doc = _envelope(
        command="export",
        mode="SIMULADOR",
        project=PROJECT,
        physical_effects=preview["physical_effects"],
        target=plan["target"],
        intent=preview["intent"],
        plan=plan,
        hash=preview["hash"],
    )
    # Preserve the v1 wire format for previously exportable intents. A partial
    # plan additionally identifies the requested bindings it cannot fulfill.
    if preview["assessment"]["pending"]:
        doc["assessment"] = preview["assessment"]
    # Bind even intent metadata not reflected in the plan hash. This is an unkeyed
    # checksum for consistency, not proof of origin, approval or authorization.
    doc["export_digest"] = sha256_hex(doc)
    # Every successful export, including its newline, must be pipeable to validate.
    if len(_wire(doc)) + 1 > MAX_INPUT_BYTES:
        raise CliError("EXPORT_TOO_LARGE", 1)
    return doc


def _result(options: Options) -> dict[str, Any]:
    exported = _read_object(exported_plan=True) if "--plan" in options.flags else None
    if exported is not None:
        if exported.get("project") != PROJECT or not isinstance(exported.get("intent"), dict):
            raise CliError("PLAN_MISMATCH", 3)
        intent = exported["intent"]  # project and target NEVER come from stdin
    else:
        intent = _read_object() if "--intent" in options.flags else None
    preview = _build(intent, replay=exported is not None)
    if type(preview["physical_effects"]) is not int or preview["physical_effects"] != 0:
        raise CliError("UNSAFE_PREVIEW", 1)
    if preview["plan"] is None and options.command in {"plan", "export", "hash", "validate"}:
        if exported is not None:
            raise CliError("PLAN_MISMATCH", 3)
        assessment = preview["assessment"]
        raise CliError("FIELD_PENDING" if assessment["pending"] else "NO_CHANGES", assessment=assessment)
    if options.command in {"validate", "export"} and preview["valid"] is not True:
        raise CliError("INVALID_PLAN", 3)
    if options.command == "export":
        return _export(preview)
    if exported is not None and _wire(exported) != _wire(_export(preview)):
        raise CliError("PLAN_MISMATCH", 3)
    fields = {key: preview[key] for key in _COMMANDS[options.command][1]}
    if options.command == "analyze":
        findings = fields["findings"]
        fields["finding_counts"] = {
            "records": len(findings),
            "distinct_buttons": len({(row["keypad_id"], row["button"]) for row in findings}),
        }
    if options.command == "inventory" and "positions" in preview:
        fields["positions"] = preview["positions"]
        fields["snapshot"] = preview["snapshot"]
    return _envelope(
        mode="SIMULADOR",
        command=options.command,
        project=PROJECT,
        physical_effects=preview["physical_effects"],
        assessment=preview["assessment"],
        **fields,
    )


def _human(doc: dict[str, Any]) -> str:
    command = doc["command"]
    lines = [
        f"SIMULADOR | {_COMMANDS[command][0]} — prévia local de {PROJECT}",
        f"Efeitos físicos: {doc['physical_effects']}",
    ]
    if command in {"doctor", "validate"}:
        lines.append("O plano sintético é válido." if doc["valid"] else "Sem plano de alteração.")
    elif command == "inventory":
        inv = doc["inventory"]
        for key, label in (("environments", "Ambientes"), ("modules", "Módulos"), ("devices", "Dispositivos")):
            lines.append(f"{label}: {len(inv[key])}")
        for env in inv["environments"]:
            lines.append(f"{env['name']} ({env['environment_id']}):")
            for device in inv["devices"]:
                if device["environment_id"] == env["environment_id"]:
                    lines.append(f"  {device['device_id']} — {device['name']}")
        for module in inv["modules"]:
            lines.append(
                f"{module['module_id']} — {module['name']}: "
                f"{len(module['inputs'])} entradas; {module['outputs']} saídas."
            )
        if "snapshot" in doc:
            states = doc["snapshot"]["states"]
            clicks = sum(s["key_event"]["event"] == "click" for s in states)
            holds = sum(s["key_event"]["event"] == "hold" for s in states)
            empty = sum(not s["actions"]["actions"] for s in states)
            lines.append(
                f"Eventos lógicos no snapshot: {len(states)} ({clicks} de clique, {holds} de pressão longa); "
                f"{empty} eventos sem ação."
            )
        if "positions" in doc:
            pads = dict.fromkeys(p["keypad_id"] for p in doc["positions"])
            lines.append(f"HomePads: {len(pads)} — {', '.join(pads)}")
            ordered = sum(p["position"] is not None for p in doc["positions"])
            lines.append(f"Posições em ordem física: {ordered}")
            lines.append(f"Registros sem ordem física: {len(doc['positions']) - ordered}")
    elif command == "analyze":
        counts = doc["finding_counts"]
        lines.append(f"Pendências: {counts['records']} achados em {counts['distinct_buttons']} teclas distintas.")
        lines.extend(f"- {f['keypad_id']}, botão {f['button']}: {f['reason']}" for f in doc["findings"])
    elif command == "plan":
        lines.append(f"Operações propostas: {len(doc['plan']['operations'])}; exclusões: {len(doc['exclusions'])}.")
        lines.extend(f"- {item}" for item in doc["operation_summaries"])
    elif command == "diff":
        lines.append(f"Eventos com alteração prevista: {len(doc['diff'])}")
        for change in doc["diff"]:
            lines.append(f"- {change['key']}: antes {_wire(change['before'])}; depois {_wire(change['after'])}")
    elif command == "report":
        lines.append(doc["report"])
    if command != "report":
        lines.extend(row["reason"] for row in doc["assessment"]["already_conforming"])
        lines.extend(row["reason"] for row in doc["assessment"]["pending"])
    if "hash" in doc:
        lines.append(f"Hash do conteúdo: {doc['hash']}")
    lines.append("Use --json para os dados estruturados. Esta prévia não autoriza execução.")
    return "\n".join(lines)


def _emit(stream: TextIO, text: str, status: int) -> int:
    try:
        print(text, file=stream, flush=True)
    except BrokenPipeError:
        # Prevent another flush at interpreter shutdown (traceback / exit 120).
        with suppress(OSError):
            stream.close()
        return 1
    except (ValueError, OSError):  # includes encoding and closed-stream errors
        return 1
    return status


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    machine = "--json" in args
    assessment = None
    try:
        options = _parse(args)
        if "--help" in options.flags:
            doc, human = _envelope(help=_HELP), _HELP
        elif "--version" in options.flags:
            doc, human = _envelope(version=__version__), f"homemanager-ai {__version__}"
        else:
            doc = _result(options)
            machine = machine or options.command == "export"
            human = "" if machine else _human(doc)
        return _emit(sys.stdout, _wire(doc) if machine else human, 0)
    except CliError as exc:
        code, status = exc.code, exc.status
        assessment = exc.assessment
    except Exception:  # noqa: BLE001 - CLI boundary; never leak exceptions or input.
        code, status = "INTERNAL_ERROR", 1
    if machine:
        error = {"schema_version": SCHEMA_VERSION, "ok": False, "error": {"code": code}}
        if assessment is not None:
            error["assessment"] = assessment
        return _emit(sys.stdout, _wire(error), status)
    lines = [f"Falha na prévia: {code}. Consulte --help."]
    if assessment is not None:
        lines.extend(row["reason"] for row in assessment["pending"] + assessment["already_conforming"])
    return _emit(sys.stderr, "\n".join(lines), status)


if __name__ == "__main__":
    raise SystemExit(main())
