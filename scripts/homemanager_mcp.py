"""Optional MCP stdio facade for a trusted local installation of the synthetic CLI."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

PROTOCOLS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
LIMIT = 256 * 1024
DESCRIPTIONS = {
    "skill": "Leia a skill homemanager-ai instalada (procedimento, não dados do projeto).",
    "help": "Consulte --help da CLI instalada: comandos e limites.",
    "doctor": "Diagnóstico da CLI HomeManager AI instalada.",
    "inventory": "Inventário e snapshot do projeto sintético system-a, sem executar alterações.",
    "analyze": "Achados de topologia, personalização e pendências na CLI.",
    "plan": "Plano previsto pela CLI, nunca aplicado. Sem bindings usa a intenção de demonstração.",
    "validate": "Valide o plano; replay=true exporta e passa os bytes a validate --plan -.",
    "hash": "Hash do conteúdo do plano previsto, não uma autorização.",
    "diff": "Consulte as mudanças previstas por evento.",
    "report": "Relatório técnico emitido pela CLI.",
    "export": "Exporte o documento do plano na resposta, sem gravar arquivo.",
}


def obj(properties, required=()):
    return {"type": "object", "properties": properties, "required": list(required), "additionalProperties": False}


ID = {"type": "string", "pattern": "^[a-zA-Z0-9_-]{1,64}$"}
ACTION = obj(
    dict.fromkeys(("device_id", "environment_id", "action_code"), ID), ("device_id", "environment_id", "action_code")
)
BINDING = obj(
    {
        "keypad_id": ID,
        "button": {"type": "integer", "minimum": 1, "maximum": 64},
        "event": {"type": "string", "enum": ["click", "hold"]},
        "actions": {"type": "array", "maxItems": 32, "items": ACTION},
    },
    ("keypad_id", "button", "event", "actions"),
)


def schema(name):
    props = {}
    if name not in {"skill", "help"}:
        props["project"] = {"type": "string", "enum": ["system-a"]}
    if name not in {"skill", "help", "doctor", "inventory"}:
        props["bindings"] = {"type": "array", "minItems": 1, "maxItems": 64, "items": BINDING}
    if name == "validate":
        props["replay"] = {"type": "boolean"}
    return obj(props)


def matches(value, spec):
    kind = spec["type"]
    if kind == "object":
        return (
            isinstance(value, dict)
            and value.keys() <= spec["properties"].keys()
            and set(spec["required"]) <= value.keys()
            and all(matches(v, spec["properties"][k]) for k, v in value.items())
        )
    if kind == "array":
        return (
            isinstance(value, list)
            and spec.get("minItems", 0) <= len(value) <= spec["maxItems"]
            and all(matches(v, spec["items"]) for v in value)
        )
    if kind == "string":
        return (
            isinstance(value, str)
            and ("enum" not in spec or value in spec["enum"])
            and ("pattern" not in spec or re.fullmatch(spec["pattern"], value) is not None)
        )
    if kind == "integer":
        return type(value) is int and spec["minimum"] <= value <= spec["maximum"]
    return kind == "boolean" and type(value) is bool


def sha(data):
    return hashlib.sha256(data).hexdigest()


def invoke(cli, verb, flags=(), data=b""):
    args = ["--help", "--json"] if verb == "help" else [verb, "--project", "system-a", "--json", *flags]
    with subprocess.Popen(
        [cli, *args],
        shell=False,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env={"LANG": "C.UTF-8", "PATH": "/usr/bin:/bin"},
        cwd=cli.parent,
    ) as process:
        try:
            raw, _ = process.communicate(data, timeout=20)
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate()
            raise
        print(
            json.dumps(
                {
                    "pid": process.pid,
                    "verb": verb,
                    "argv": [str(cli), *args],
                    "exit": process.returncode,
                    "stdin_sha256": sha(data),
                    "stdout_sha256": sha(raw),
                    "bytes": len(raw),
                }
            ),
            file=sys.stderr,
            flush=True,
        )
        if len(raw) > LIMIT:
            raise ValueError("response exceeds transport limit")
        return raw, process.returncode


def content(raw, code):
    return {
        "content": [{"type": "text", "text": raw.decode("utf-8")}],
        "isError": code != 0,
        "_meta": {"homemanager-ai/exitCode": code},
    }


def call(cli, skill, name, args):
    if not isinstance(name, str) or name not in DESCRIPTIONS or not matches(args, schema(name)):
        raise ValueError("invalid tool or arguments")
    if name == "skill":
        with skill.open("rb") as f:
            raw = f.read(LIMIT + 1)
        if len(raw) > LIMIT:
            raise ValueError("skill exceeds transport limit")
        return {"content": [{"type": "text", "text": raw.decode("utf-8")}], "isError": False}
    flags, data = [], b""
    if "bindings" in args:
        raw, code = invoke(cli, "inventory")
        if code:
            return content(raw, code)
        target = json.loads(raw)["inventory"]["system"]
        data = json.dumps({"target": target, "bindings": args["bindings"]}, separators=(",", ":")).encode()
        if len(data) > LIMIT:
            raise ValueError("intent too large")
        flags = ["--intent", "-"]
    if args.get("replay"):
        data, code = invoke(cli, "export", flags, data)
        if code:
            return content(data, code)
        flags = ["--plan", "-"]
    return content(*invoke(cli, name, flags, data))


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate key")
    return result


def serve(cli, skill):
    ready = False
    while line := sys.stdin.buffer.readline(LIMIT + 1):
        if len(line) > LIMIT:  # Close the connection rather than interpret a truncated frame.
            return 2
        ident = None
        try:
            request = json.loads(line.decode(), object_pairs_hook=unique)
            if not isinstance(request, dict) or request.get("jsonrpc") != "2.0":
                raise ValueError
            ident = request.get("id")
            method = request.get("method")
            if ident is None:
                continue
            if type(ident) not in {str, int}:
                ident = None
                raise ValueError
            p = request.get("params", {})
            if not isinstance(p, dict):
                raise ValueError
            if method == "initialize":
                version = p.get("protocolVersion")
                result = {
                    "protocolVersion": version if version in PROTOCOLS else PROTOCOLS[0],
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "homemanager-ai", "version": "0.1.0"},
                }
                ready = True
            elif not ready:
                raise ValueError
            elif method == "tools/list":
                result = {
                    "tools": [
                        {
                            "name": n,
                            "description": d,
                            "inputSchema": schema(n),
                            "annotations": {"readOnlyHint": True, "openWorldHint": False, "destructiveHint": False},
                        }
                        for n, d in DESCRIPTIONS.items()
                    ]
                }
            elif method == "tools/call":
                if p.keys() - {"name", "arguments", "_meta"}:
                    raise ValueError
                result = call(cli, skill, p.get("name"), p.get("arguments", {}))
            elif method == "ping":
                result = {}
            else:
                print(
                    json.dumps(
                        {"jsonrpc": "2.0", "id": ident, "error": {"code": -32601, "message": "Method not found"}}
                    ),
                    flush=True,
                )
                continue
            payload = {"result": result}
        except (ValueError, TypeError, RecursionError, KeyError):
            payload = {"error": {"code": -32602, "message": "Invalid request or parameters"}}
        except (OSError, subprocess.TimeoutExpired):
            payload = {"error": {"code": -32603, "message": "Installed component unavailable"}}
        print(json.dumps({"jsonrpc": "2.0", "id": ident, **payload}), flush=True)
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--cli", type=Path, required=True)
    parser.add_argument("--skill", type=Path, required=True)
    opts = parser.parse_args()
    if not opts.cli.is_absolute() or not opts.skill.is_absolute():
        parser.error("operator must select absolute installed paths")
    sys.exit(serve(opts.cli, opts.skill))
