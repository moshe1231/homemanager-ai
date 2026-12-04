#!/usr/bin/env python3
"""Sanitization gate for hermes-homemanager.

Scans repository content for secrets, personal data and private identifiers
before it reaches (or while it sits in) the repository.

Two rule sources:
  1. Generic patterns defined in this file (safe to publish).
  2. A PRIVATE denylist of literal identifiers (real system codes, client
     names, order numbers, handles). Its path comes from the environment
     variable HHM_PRIVATE_DENYLIST and it must never be committed.
     Lines starting with "re:" are treated as regular expressions.

Binary files are never accepted silently: they fail unless their sha256 is
listed in scripts/sanitization-binary-allowlist.txt after a manual review.

Exit codes: 0 clean, 1 findings, 2 configuration error.
Usage:
  scripts/check_sanitization.py                 # staged files (pre-commit)
  scripts/check_sanitization.py --all           # tracked + untracked, non-ignored files
  scripts/check_sanitization.py --history       # every blob and commit message reachable from any ref
  scripts/check_sanitization.py --message FILE  # a commit message (commit-msg hook)
  scripts/check_sanitization.py PATH...         # explicit files

Limits: literal rules only catch what is listed; automated scanning does not
replace a human review of proprietary or identifiable corporate content.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
from pathlib import Path, PurePosixPath

ALLOWED_EMAIL_DOMAINS = ("example.com", "example.org", "example.net", "users.noreply.github.com", "invalid")
# Exact addresses: the committer GitHub itself records on merges made through its interface.
ALLOWED_EMAILS = frozenset({"noreply@github.com"})
ALLOWED_IPS = re.compile(r"^(127\.0\.0\.1|0\.0\.0\.0|192\.0\.2\.\d+|198\.51\.100\.\d+|203\.0\.113\.\d+)$")

GENERIC_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("private-key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("github-token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b")),
    ("slack-token", re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}\b")),
    ("bearer-literal", re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{24,}")),
    (
        "assigned-secret",
        re.compile(r"(?i)\b(api[_-]?key|secret|token|password|passwd|senha)\b\s*[:=]\s*['\"]?[^\s'\"<>]{8,}"),
    ),
    ("totp-uri", re.compile(r"otpauth://", re.I)),
    ("cnpj", re.compile(r"\b\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}\b|\b\d{14}\b")),
    ("cpf", re.compile(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b")),
    ("br-phone", re.compile(r"\(\d{2}\)\s?\d{4,5}-\d{4}")),
    ("hermes-vault-handle", re.compile(r"\bvault_[0-9a-f]{12}\b")),
    ("tailnet-host", re.compile(r"\b[a-z0-9-]+\.[a-z0-9-]+\.ts\.net\b", re.I)),
    ("sharepoint-url", re.compile(r"[a-z0-9-]+\.sharepoint\.com", re.I)),
    ("teams-url", re.compile(r"teams\.microsoft\.com/l/", re.I)),
    ("zigbee-mac", re.compile(r"\b[0-9A-F]{16}\b")),
]
EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")
IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
BINARY_SUFFIXES = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".pdf",
    ".zip",
    ".gz",
    ".ttf",
    ".otf",
    ".woff",
    ".woff2",
    ".ico",
    ".bkp",
    ".db",
    ".sqlite",
}
SELF_PATH = "scripts/check_sanitization.py"
# Narrow the old whole-file exemption to the sole literal regex declaration that
# matches its own rule. Key = exact file, rule, SHA-256 of complete UTF-8 source line.
# The fixed, reviewed declaration is unchanged in preserved history. Other rules and
# appended findings remain scanned, even in this file. This is not a secret exemption.
SOURCE_EXCEPTIONS = {
    (
        SELF_PATH,
        "totp-uri",
        "f92843e1b2b1711c9d15d938db4d7ef27c4976316886f2df9d366a8f77a28a54",
    ): "Literal URI scheme in the scanner's own regex declaration, not a credential",
}
BINARY_ALLOWLIST = "scripts/sanitization-binary-allowlist.txt"
HISTORY_EXCEPTIONS = "scripts/sanitization-history-exceptions.txt"
SCOPED_EXCEPTIONS = "scripts/sanitization-exceptions.json"
# A JSON list, each entry containing exactly: path (repository-relative, no globs), line
# (positive integer), rule (known rule ID), match_sha256 (complete UTF-8 regex match),
# justification (non-empty, reviewed, non-sensitive rationale). One entry exempts ONE
# occurrence, never a whole line. Inline annotations have no effect. Tree exceptions
# never apply to history or commit messages; immutable history has its separate ledger.
ExceptionKey = tuple[str, int, str, str]


def load_private_rules() -> list[tuple[str, re.Pattern[str]]]:
    path = os.environ.get("HHM_PRIVATE_DENYLIST", "")
    if not path:
        raise ValueError("private denylist is required")
    p = Path(path)
    rules = []
    for raw in p.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("re:"):
            rules.append(("private-pattern", re.compile(line[3:], re.I)))
        elif line.startswith("rcs:"):  # case-sensitive pattern (e.g. short uppercase vendor codes)
            rules.append(("private-pattern", re.compile(line[4:])))
        else:
            rules.append(("private-literal", re.compile(re.escape(line), re.I)))
    return rules


def git(root: Path, *args: str, stdin: bytes | None = None) -> bytes:
    # Inspect the objects Git really stores: refs/replace must not substitute what is read.
    env = {**os.environ, "GIT_NO_REPLACE_OBJECTS": "1"}
    return subprocess.run(["git", *args], cwd=root, input=stdin, env=env, capture_output=True, check=True).stdout


# Index entries the gate can inspect as content. Symlinks (120000) are never resolved: a link
# could point outside the repository, and its target string is not the content Git would ship
# to a reader of the path. Gitlinks (160000) and any other mode are unsupported. Fail closed.
INSPECTABLE_MODES = {"100644", "100755"}
# `git diff --cached --no-renames` statuses. A/M/T carry a new index object to inspect; D has
# nothing to inspect; U (unmerged), X (unknown) and anything else are explicit failures.
STAGED_CONTENT_STATUSES = {"A", "M", "T"}
STAGED_NO_CONTENT_STATUSES = {"D"}
OBJECT_ID = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")


def index_entries(root: Path, *paths: str) -> dict[str, tuple[str, str]]:
    """Map path -> (mode, object id) for stage-0 index entries; any unmerged stage fails."""
    raw = git(root, "ls-files", "--stage", "-z", "--", *paths)
    entries: dict[str, tuple[str, str]] = {}
    for record in raw.split(b"\0"):
        if not record:
            continue
        meta, sep, path_bytes = record.partition(b"\t")
        parts = meta.decode("ascii").split(" ")
        if not sep or len(parts) != 3 or not OBJECT_ID.fullmatch(parts[1]):
            raise ValueError("invalid index entry")
        mode, sha, stage = parts
        path = path_bytes.decode("utf-8")
        if stage != "0" or path in entries:
            raise ValueError("unmerged index entry")
        entries[path] = (mode, sha)
    return entries


def index_blob(root: Path, mode: str, sha: str) -> bytes:
    """Return exactly the staged object, refusing links, gitlinks and non-blob objects."""
    if mode not in INSPECTABLE_MODES:
        raise ValueError("unsupported index entry type")
    if git(root, "cat-file", "-t", sha).strip() != b"blob":
        raise ValueError("invalid index object")
    return git(root, "cat-file", "blob", sha)


class RefExistenceCheckUnsupported(ValueError):
    """Git cannot distinguish an absent initial branch from a ref lookup failure."""


def staged_base(root: Path) -> str:
    """Use the empty tree only when Git proves that HEAD names an absent branch."""
    try:
        return git(root, "rev-parse", "--verify", "--quiet", "HEAD^{commit}").decode("ascii").strip()
    except subprocess.CalledProcessError as exc:
        if exc.returncode != 1:
            raise
    # Do not recurse through symbolic refs or inspect loose refs ourselves: packed refs
    # and repositories using a different ref backend must get the same decision.
    ref = os.fsdecode(git(root, "symbolic-ref", "--no-recurse", "HEAD").removesuffix(b"\n"))
    if not ref.startswith("refs/heads/"):
        raise ValueError("invalid initial branch")
    git(root, "check-ref-format", ref)
    try:
        git(root, "show-ref", "--exists", ref)
    except subprocess.CalledProcessError as exc:
        if exc.returncode == 129:  # unsupported option, not an absent ref
            raise RefExistenceCheckUnsupported from None
        if exc.returncode != 2:  # only 2 means not found
            raise
        return git(root, "hash-object", "-t", "tree", "--stdin", stdin=b"").decode("ascii").strip()
    raise ValueError("existing HEAD does not resolve to a commit")


def staged_candidates(root: Path) -> list[tuple[str, str, str]]:
    """Every staged change, as (path, mode, object id) to inspect; nothing is filtered silently.

    The diff tells which paths changed; the index itself is the authority for mode and object.
    Both must agree, so content always corresponds to what the commit would record. Plumbing
    (`diff-index`) is used so porcelain settings such as `diff.ignoreSubmodules` or a
    `.gitmodules` `ignore = all` cannot drop entries; submodules are never ignored.
    """
    base = staged_base(root)
    raw = git(
        root, "diff-index", "--cached", "--raw", "-z", "--no-renames", "--no-abbrev", "--ignore-submodules=none", base
    )
    fields = raw.split(b"\0")
    if fields and fields[-1] == b"":
        fields.pop()
    if len(fields) % 2:
        raise ValueError("invalid staged diff")
    index = index_entries(root)
    candidates = []
    seen: set[str] = set()
    for meta_bytes, path_bytes in zip(fields[0::2], fields[1::2], strict=True):
        meta = meta_bytes.decode("ascii").split(" ")
        path = path_bytes.decode("utf-8")
        if len(meta) != 5 or not meta[0].startswith(":") or path in seen:
            raise ValueError("invalid staged diff")
        seen.add(path)
        _src_mode, dst_mode, _src_sha, dst_sha, status = meta[0][1:], meta[1], meta[2], meta[3], meta[4]
        if status in STAGED_NO_CONTENT_STATUSES:
            if path in index:
                raise ValueError("inconsistent staged deletion")
            continue
        if status not in STAGED_CONTENT_STATUSES:
            raise ValueError("unsupported staged status")
        if index.get(path) != (dst_mode, dst_sha):
            raise ValueError("staged diff does not match the index")
        candidates.append((path, dst_mode, dst_sha))
    return candidates


def load_binary_allowlist(root: Path, staged: bool = False) -> set[tuple[str, str]]:
    data = optional_config(root, BINARY_ALLOWLIST, staged)
    result = set()
    if data is None:
        return result
    for raw in data.decode("utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(maxsplit=4)
        if len(parts) != 5 or not re.fullmatch(r"[0-9a-f]{64}", parts[0]):
            raise ValueError("invalid binary review")
        digest, path, _reviewer, date, _reason = parts
        if PurePosixPath(path).is_absolute() or ".." in PurePosixPath(path).parts:
            raise ValueError("invalid binary path")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
            raise ValueError("invalid binary review date")
        result.add((path, digest))
    return result


def read_candidate(root: Path, path: str) -> bytes:
    # Do not follow links into private or unrelated directories; do not block on FIFOs.
    candidate = root / path
    for part in (candidate, *candidate.parents):
        if part == root:
            break
        if part.is_symlink():
            raise ValueError("unsupported candidate link")
    if not stat.S_ISREG(candidate.stat().st_mode):
        raise ValueError("unsupported candidate type")
    return candidate.read_bytes()


def optional_config(root: Path, path: str, staged: bool = False) -> bytes | None:
    if staged:
        # Same rules as candidates: only a stage-0 regular blob from the index is configuration.
        entry = index_entries(root, path).get(path)
        if entry is None:
            return None
        return index_blob(root, *entry)
    try:
        return read_candidate(root, path)
    except FileNotFoundError:
        return None


def load_scoped_exceptions(root: Path, staged: bool) -> set[ExceptionKey]:
    data = optional_config(root, SCOPED_EXCEPTIONS, staged)
    if data is None:
        return set()
    entries = json.loads(data.decode("utf-8"))
    if not isinstance(entries, list):
        raise ValueError("invalid exceptions")
    result = set()
    names = {name for name, _ in GENERIC_RULES} | {"email", "ipv4", "private-literal", "private-pattern"}
    fields = {"path", "line", "rule", "match_sha256", "justification"}
    for entry in entries:
        if not isinstance(entry, dict) or entry.keys() != fields:
            raise ValueError("invalid exception fields")
        path, line, rule, digest, reason = (entry[k] for k in ("path", "line", "rule", "match_sha256", "justification"))
        if (
            not isinstance(path, str)
            or not path
            or PurePosixPath(path).is_absolute()
            or PurePosixPath(path).as_posix() != path
            or ".." in PurePosixPath(path).parts
            or any(c in path for c in "*?[]\\\x00\n\r")
            or type(line) is not int
            or line < 1
            or not isinstance(rule, str)
            or rule not in names
            or not isinstance(digest, str)
            or not re.fullmatch(r"[0-9a-f]{64}", digest)
            or not isinstance(reason, str)
            or not reason.strip()
        ):
            raise ValueError("invalid exception scope")
        key = (path, line, rule, digest)
        if key in result:
            raise ValueError("duplicate exception")
        result.add(key)
    return result


def load_history_exceptions(root: Path) -> set[tuple[str, str, str]]:
    data = optional_config(root, HISTORY_EXCEPTIONS)
    result = set()
    if data is None:
        return result
    names = {name for name, _ in GENERIC_RULES} | {"email", "ipv4", "private-literal", "private-pattern"}
    for raw in data.decode("utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(maxsplit=3)
        if (
            len(parts) != 4
            or not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", parts[0])
            or not re.fullmatch(r"[1-9][0-9]*", parts[1])
            or parts[2] not in names
        ):
            raise ValueError("invalid history exception")
        result.add((parts[0], parts[1], parts[2]))
    return result


def is_binary(path: str, data: bytes) -> bool:
    if Path(path).suffix.lower() in BINARY_SUFFIXES or b"\0" in data:
        return True
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return True
    return False


# Only the two reviewed pip-compile lockfile paths may mask hash tokens. A token must
# occur in a pinned requirement or its continued, indented hash options, not a comment,
# arbitrary assignment, another file, or a commit message. Keep every neighboring byte.
PIP_LOCKFILES = {"requirements/dev-py312.lock", "requirements/dev-py314.lock"}
PIP_HASH = re.compile(r"(?<!\S)--hash=sha256:[0-9a-f]{64}(?=$|[ \t])")
PIP_PIN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*(?:\[[A-Za-z0-9,._-]+\])?==[A-Za-z0-9.!+_-]+(?=$|[ \t])")


def scan_text(text: str, rules, path: str = "") -> list[tuple[int, str, str]]:
    findings = []
    continued_pin = False
    for n, original in enumerate(text.splitlines(), 1):
        line = original
        pinned = PIP_PIN.match(line)
        hash_option = continued_pin and line.startswith((" ", "\t")) and line.lstrip().startswith("--hash=")
        continued_pin = False
        if path in PIP_LOCKFILES and (pinned or hash_option):
            offset = pinned.end() if pinned else 0
            masked = list(line)
            while True:
                while offset < len(line) and line[offset] in " \t":
                    offset += 1
                match = PIP_HASH.match(line, offset)
                if match is None:
                    break
                masked[match.start() : match.end()] = " " * len(match.group(0))
                offset = match.end()
            continued_pin = line[offset:].strip() == "\\"
            line = "".join(masked)
        for name, rx in rules:
            for m in rx.finditer(line):
                findings.append((n, name, hashlib.sha256(m.group(0).encode()).hexdigest()))
        for m in EMAIL.finditer(line):
            dom = m.group(1).lower()
            if m.group(0).lower() in ALLOWED_EMAILS:
                continue
            if not any(dom == d or dom.endswith("." + d) for d in ALLOWED_EMAIL_DOMAINS):
                findings.append((n, "email", hashlib.sha256(m.group(0).encode()).hexdigest()))
        for m in IPV4.finditer(line):
            if not ALLOWED_IPS.match(m.group(0)) and all(0 <= int(x) <= 255 for x in m.group(0).split(".")):
                findings.append((n, "ipv4", hashlib.sha256(m.group(0).encode()).hexdigest()))
    return findings


class Gate:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.private = load_private_rules()
        self.all_rules = GENERIC_RULES + self.private
        self.binary_ok: set[tuple[str, str]] = set()
        self.total = 0
        self.checked = 0
        self.known = 0
        self.blob: str | None = None
        self.exceptions: set[tuple[str, str, str]] = set()
        self.scoped: set[ExceptionKey] = set()
        self.exempted = 0

    def check(self, label: str, path: str, data: bytes) -> None:
        if is_binary(path, data):
            digest = hashlib.sha256(data).hexdigest()
            if (path, digest) not in self.binary_ok:
                print("binary-file: <redacted>")
                self.total += 1
            self.checked += 1
            return
        text = data.decode("utf-8")
        lines = text.splitlines()
        remaining = self.scoped.copy()
        findings = scan_text(text, self.all_rules, path)
        self.checked += 1
        for n, name, digest in findings:
            source_key = (path, name, hashlib.sha256(lines[n - 1].encode()).hexdigest())
            if source_key in SOURCE_EXCEPTIONS:
                self.exempted += 1
                continue
            key = (path, n, name, digest)
            if not self.blob and path != "COMMIT_MSG" and key in remaining:
                remaining.remove(key)
                self.exempted += 1
                continue
            if self.blob and (self.blob, str(n), name) in self.exceptions:
                print(f"{name}: <redacted> [known history finding]")
                self.known += 1
                continue
            print(f"{name}: <redacted>")
            self.total += 1


class RedactedArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        self.exit(2, "SANITIZATION FAILED: configuration-error\n")


def main() -> int:
    ap = RedactedArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--all", action="store_true")
    mode.add_argument("--history", action="store_true")
    mode.add_argument("--message", metavar="FILE")
    args = ap.parse_args()
    if args.paths and (args.all or args.history or args.message):
        ap.error("ambiguous candidate selection")
    gate = None
    try:
        root = Path(git(Path.cwd(), "rev-parse", "--show-toplevel").decode().strip())
        gate = Gate(root)
        return inspect_candidates(root, gate, args)
    except (OSError, subprocess.SubprocessError, ValueError, re.error) as exc:
        checked = gate.checked if gate else 0
        hint = ""
        if isinstance(exc, RefExistenceCheckUnsupported):
            hint = "; first-commit check requires Git 2.43+ (show-ref --exists)"
        print(f"SANITIZATION FAILED: inspection-error; {checked} item(s) checked{hint}", file=sys.stderr)
        return 2


def inspect_candidates(root: Path, gate: Gate, args: argparse.Namespace) -> int:
    staged = not args.paths and not args.all and not args.history and not args.message
    gate.binary_ok = load_binary_allowlist(root, staged)
    if not args.history and not args.message:
        staged = not args.paths and not args.all
        gate.scoped = load_scoped_exceptions(root, staged)
    if args.message:
        text = Path(args.message).read_text(encoding="utf-8")
        # Git may persist leading '#' lines with -F or --cleanup=verbatim. Inspect the
        # complete message conservatively; never guess which bytes a cleanup mode drops.
        gate.check("commit-message", "COMMIT_MSG", text.encode())
    elif args.history:
        # Known findings in immutable (preserved) history: "<blob_sha> <line> <rule> <justification>".
        # They are reported but not counted; they must be removed by a fresh history before publication.
        gate.exceptions = load_history_exceptions(root)
        objects = git(root, "rev-list", "--all", "--objects", "--no-object-names").decode().splitlines()
        types = {sha: git(root, "cat-file", "-t", sha).decode().strip() for sha in objects}
        commits = [sha for sha, kind in types.items() if kind == "commit"]
        roots = set(commits)
        contexts: set[tuple[str, str]] = set()
        # A blob can have multiple paths (including renames) with different scanning
        # rules. SHA-only deduplication would let a lockfile mask another path.
        refs = git(root, "for-each-ref", "--format=%(objectname)").decode().splitlines()
        for ref in refs:
            target = git(root, "rev-parse", f"{ref}^{{}}").decode().strip()
            kind = types.get(target)
            if kind == "tree":
                roots.add(target)
            elif kind == "blob":
                contexts.add((target, ""))
        for tree in sorted(roots):
            for raw in git(root, "ls-tree", "-r", "-z", "--full-tree", tree).split(b"\0"):
                if not raw:
                    continue
                meta, path = raw.split(b"\t", 1)
                _mode, kind, sha = meta.decode().split()
                if kind != "blob":
                    raise ValueError("unsupported history entry")
                contexts.add((sha, path.decode("utf-8")))
        seen = {sha for sha, _ in contexts}
        # Include otherwise unnamed blobs reachable directly from refs.
        contexts.update((sha, "") for sha, kind in types.items() if kind == "blob" and sha not in seen)
        seen = {sha for sha, _ in contexts}
        for sha, path in sorted(contexts):
            gate.blob = sha
            gate.check("history", path, git(root, "cat-file", "-p", sha))
        gate.blob = None
        # Read raw objects instead of delimiting git-log output with bytes that may
        # also occur in user-controlled commit bodies. Never replace undecodable data.
        for sha in commits:
            raw = git(root, "cat-file", "-p", sha).decode("utf-8")
            header, separator, body = raw.partition("\n\n")
            identities = [ln for ln in header.splitlines() if ln.startswith(("author ", "committer "))]
            if not separator or len(identities) != 2:
                raise ValueError("invalid commit envelope")
            gate.check("commit", "COMMIT_MSG", ("\n".join(identities) + "\n" + body).encode())
        print(
            f"history: {len(seen)} unique blob(s), {len(contexts)} blob context(s), "
            f"{len(commits)} commit(s) incl. author/committer identities"
        )
    else:
        if not args.paths and not args.all:
            # Staged mode (pre-commit): inspect the exact index objects of every staged change.
            for rel, mode, sha in staged_candidates(root):
                gate.check(rel, rel, index_blob(root, mode, sha))
        else:
            if args.paths:
                files = [Path(os.path.abspath(p)).relative_to(root).as_posix() for p in args.paths]
            else:
                raw = git(root, "ls-files", "-co", "--exclude-standard", "-z").decode()
                files = [f for f in raw.split("\0") if f]
            for rel in dict.fromkeys(files):
                gate.check(rel, rel, read_candidate(root, rel))

    if gate.total:
        print(f"\nSANITIZATION FAILED: {gate.total} finding(s).", file=sys.stderr)
        return 1
    known = f"; {gate.known} known history finding(s) listed in {HISTORY_EXCEPTIONS}" if gate.known else ""
    scoped = f"; {gate.exempted} scoped exception(s)" if gate.exempted else ""
    print(f"sanitization OK ({gate.checked} item(s) checked{known}{scoped})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
