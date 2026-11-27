"""Install the synthetic preview in a dedicated user-owned prefix. Default: preview changes only."""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import tomllib
import uuid
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = "skills/homemanager-ai/SKILL.md"
CLI = "homemanager-ai"
ADAPTERS = {
    "codex": Path("workspace/.agents") / SKILL,
    "claude": Path("workspace/.claude") / SKILL,
    "hermes": Path("hermes-home") / SKILL,
}
RECEIPT = ".homemanager-preview-v0.json"
RUNTIME = {"pydantic", "pydantic-core", "typing-inspection", "typing-extensions", "annotated-types"}
BACKEND = {"hatchling", "tomlkit", "packaging", "pathspec", "pluggy", "trove-classifiers"}


class Refused(ValueError):
    """A path, receipt, artifact or transition could not be verified."""


def check(condition, why):
    if not condition:
        raise Refused(why)


def detect():
    path = os.pathsep.join(p for p in os.get_exec_path() if os.path.isabs(p))
    for agent in ADAPTERS:
        print(f"{agent}: {'detected' if path and shutil.which(agent, path=path) else 'not detected'}")
    print("standalone: always available")


def directory_chain(path, *, private_from=None):
    for p in (*reversed(path.parents), path):
        try:
            info = p.lstat()
        except FileNotFoundError:
            return
        check(stat.S_ISDIR(info.st_mode), f"not a real directory: {p}")
        if private_from is not None:
            # The caller chooses a trusted parent path. Its own subtree must not be shared,
            # even with the user's group. Above it allow a trusted group's project container.
            write_bits = 0o022 if p.is_relative_to(private_from) else 0o002
            check(
                info.st_uid in {0, os.getuid()}
                and (not info.st_mode & write_bits or (info.st_uid == 0 and info.st_mode & stat.S_ISVTX)),
                f"untrusted directory: {p}",
            )


def regular(path):
    directory_chain(path.parent)
    check(stat.S_ISREG(path.lstat().st_mode), f"not a regular file: {path}")
    return path.read_bytes()


def source():
    """Snapshot only package inputs, never the checkout's caches, homes or other projects."""
    files = {k: regular(ROOT / k) for k in ("pyproject.toml", "README.md", SKILL)}
    meta = tomllib.loads(files["pyproject.toml"].decode())
    check(CLI in meta["project"].get("scripts", {}), f"missing {CLI} entry point")
    pkg = ROOT / "src/hermes_homemanager"
    directory_chain(pkg)
    for base, dirs, names in os.walk(pkg, onerror=raise_error):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for d in dirs:
            directory_chain(Path(base, d))
        for name in names:
            p = Path(base, name)
            if not name.endswith((".pyc", ".pyo")):
                files[str(p.relative_to(ROOT))] = regular(p)
    return files, locked_requirements()


def locked_requirements():
    lock = ROOT / f"requirements/dev-py3{sys.version_info.minor}.lock"
    pins = {}
    for line in regular(lock).decode().replace("\\\n", " ").splitlines():
        name = line.partition("==")[0]
        if name in RUNTIME | BACKEND:
            check(
                name not in pins and re.fullmatch(r"[\w.-]+==[\w.]+(?:\s+--hash=sha256:[0-9a-f]{64})+", line),
                f"invalid pin: {name}",
            )
            pins[name] = line
    check(pins.keys() == RUNTIME | BACKEND, "incomplete runtime/build lock; refusing unpinned fallback")
    return pins


def raise_error(exc):
    raise exc


def build(directory, inputs, pins, wheelhouse):
    """Build offline from the source snapshot after obtaining only hash-locked wheels."""
    with tempfile.TemporaryDirectory(dir=directory, prefix=".build-") as tmp:
        work = Path(tmp)
        env = {
            "PATH": os.defpath,
            "HOME": tmp,
            "TMPDIR": tmp,
            "PIP_CONFIG_FILE": os.devnull,
            "PIP_DISABLE_PIP_VERSION_CHECK": "1",
            "PIP_NO_CACHE_DIR": "1",
            "PIP_NO_INPUT": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONNOUSERSITE": "1",
        }

        def call(*args):
            subprocess.run(args, stdin=subprocess.DEVNULL, check=True, env=env, cwd=work)

        builder = work / "builder"
        venv = directory / "venv"
        call(sys.executable, "-IB", "-m", "venv", builder)
        call(sys.executable, "-IB", "-m", "venv", "--copies", "--without-pip", venv)
        pip = [builder / "bin/python", "-IB", "-m", "pip"]
        py = venv / "bin/python"
        index = ["--no-index", "--find-links", wheelhouse] if wheelhouse else ["--index-url", "https://pypi.org/simple"]
        for group, target in ((BACKEND, []), (RUNTIME, ["--python", py])):
            req = work / "pins.txt"
            req.write_text("\n".join(pins[n] for n in sorted(group)) + "\n")
            call(*pip, *target, "install", "--no-compile", "--only-binary=:all:", "--require-hashes", *index, "-r", req)
        src = work / "source"
        for name, data in inputs.items():
            path = src / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        call(*pip, "wheel", "--no-index", "--no-deps", "--no-build-isolation", "-w", work, src)
        (wheel,) = work.glob("*.whl")
        call(*pip, "--python", py, "install", "--no-compile", "--no-index", "--no-deps", wheel)
        call(*pip, "--python", py, "check")
        entry = venv / "bin" / CLI
        check(entry.is_file(), "package did not install its console script")
        # Using -IB keeps bytecode and ambient PYTHONPATH out of immutable releases. pip's generated
        # script may have a /bin/sh trampoline for long/spaced prefixes: its body is valid Python too.
        wrapper = directory / "bin" / CLI
        wrapper.parent.mkdir()
        wrapper.write_text(f'#!/bin/sh\nexec {shlex.quote(str(py))} -IB {shlex.quote(str(entry))} "$@"\n')
        wrapper.chmod(0o700)
        (directory / "SKILL.md").write_bytes(inputs[SKILL])
        call(wrapper, "--version")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(items):
    return sha(json.dumps(sorted(items), ensure_ascii=True).encode())


def inventory(root):
    """Never follow links. Include extras, empty directories, link targets and permission changes."""
    directory_chain(root)
    items = []
    for base, dirs, names in os.walk(root, onerror=raise_error):
        for name in dirs + names:
            path = Path(base, name)
            st = path.lstat()
            if stat.S_ISLNK(st.st_mode):
                value = os.readlink(path)
            elif stat.S_ISDIR(st.st_mode):
                value = ""
            else:
                check(stat.S_ISREG(st.st_mode) and st.st_nlink == 1, f"unexpected file type: {path}")
                value = sha(path.read_bytes())
            items.append((str(path.relative_to(root)), st.st_mode, value))
    return items


def tree_hash(root):
    return digest(inventory(root))


def retire(prefix, old):
    """Remove only the verified inventory, never recursively delete a published directory."""
    discard = prefix / (".retired-" + uuid.uuid4().hex)
    (prefix / old["release"]).rename(discard)
    entries = inventory(discard)
    check(digest(entries) == old["tree"], f"retired tree changed; preserved: {discard}")
    for name, mode, _ in sorted(entries, key=lambda row: -row[0].count("/")):
        p = discard / name
        directory_chain(p.parent)
        if stat.S_ISDIR(mode):
            p.rmdir()  # additions are not in the inventory and are never unlinked
        else:
            p.unlink()
    discard.rmdir()


def validate_state(s):
    if s is None:
        return
    check(isinstance(s, dict) and s.keys() == {"release", "source", "tree", "agents"}, "invalid generation receipt")
    check(re.fullmatch(r"release-[a-f0-9]{32}", s["release"]), "invalid release name")
    check(all(re.fullmatch(r"[a-f0-9]{64}", s[k]) for k in ("source", "tree")), "invalid digest")
    agents = s["agents"]
    check(
        isinstance(agents, list) and all(a in ADAPTERS for a in agents) and agents == sorted(set(agents)),
        "invalid adapter set",
    )


def ledger(prefix, old, new):
    # The before/after pair is a redo journal. Atomic replace never publishes half a receipt.
    with tempfile.NamedTemporaryFile(dir=prefix, delete=False) as temp:
        temp.write(json.dumps({"prefix": str(prefix), "before": old, "after": new}).encode())
        temp.flush()
        os.fsync(temp.fileno())
    os.replace(temp.name, prefix / RECEIPT)


def read_ledger(prefix):
    receipt = prefix / RECEIPT
    st = receipt.lstat()
    check(st.st_nlink == 1 and st.st_uid == os.getuid() and st.st_mode & 0o077 == 0, "unsafe receipt")
    data = json.loads(regular(receipt))
    check(
        isinstance(data, dict) and data.keys() == {"prefix", "before", "after"} and data["prefix"] == str(prefix),
        "invalid receipt or moved installation",
    )
    for key in ("before", "after"):
        validate_state(data[key])
    return data["before"], data["after"]


def links(prefix, state):
    if not state:
        return {}
    result = {prefix / "current": state["release"]}
    for agent in state["agents"]:
        path = prefix / ADAPTERS[agent]
        result[path] = os.path.relpath(prefix / "current/SKILL.md", path.parent)
    return result


def link_changes(prefix, old, new, recovering):
    before, after = links(prefix, old), links(prefix, new)
    changes = []
    for path in sorted(before.keys() | after.keys(), key=lambda p: (p.name == "current", str(p))):
        directory_chain(path.parent, private_from=prefix.parent)
        actual = os.readlink(path) if path.is_symlink() else None
        check(actual is not None or not os.path.lexists(path), f"not an owned link: {path}")
        allowed = {before.get(path)}
        if recovering:
            allowed.add(after.get(path))
        check(actual in allowed, f"link collision or missing owned link: {path}")
        target = after.get(path)
        if actual != target:
            changes.append((path, target, actual))
    return changes


def publish(prefix, old, new, recovering, apply):
    changes = link_changes(prefix, old, new, recovering)
    remove = old and (not new or old["release"] != new["release"])
    for path, target, _actual in changes:
        print(f"{'link' if target else 'unlink'} {path}" + (f" -> {target}" if target else ""))
    if remove:
        print(f"retire verified core: {prefix / old['release']}")
    if not apply:
        return
    if not recovering:
        ledger(prefix, old, new)
    for path, target, actual in changes:
        if target is None:
            path.unlink()
        elif actual is None:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.symlink_to(target)
        else:
            # Only the verified 'current' link can change target. Rename is atomic for readers.
            tmp = prefix / (".switch-" + uuid.uuid4().hex)
            tmp.symlink_to(target)
            os.replace(tmp, path)
    if remove and os.path.lexists(prefix / old["release"]):
        # Detach before removal: if killed during cleanup, recovery never deletes a partial tree.
        retire(prefix, old)
    if new:
        ledger(prefix, new, new)
    else:
        (prefix / RECEIPT).unlink()


def verify(prefix, old, new):
    for state in (new, old if old != new else None):
        if not state:
            continue
        path = prefix / state["release"]
        if state != new and not os.path.lexists(path):
            continue  # already retired during an interrupted cleanup
        check(tree_hash(path) == state["tree"], f"core changed; preserved: {path}")


def check_prefix(prefix):
    check(
        prefix.is_absolute() and prefix != Path("/") and ".." not in prefix.parts and prefix.anchor == "/",
        "prefix must be an absolute, normalized path",
    )
    check(not any(c in str(prefix) for c in "\r\n\0"), "unsafe prefix")
    home = Path.home()
    check(prefix != home and prefix != ROOT, "use a new dedicated prefix")
    check(not ({".hermes", ".claude", ".codex", ".agents", ".git"} & set(prefix.parts)), "not inside agent profiles")
    for k in ("HERMES_HOME", "CLAUDE_CONFIG_DIR", "CODEX_HOME"):
        if os.environ.get(k):
            profile = Path(os.environ[k]).absolute()
            check(not prefix.is_relative_to(profile), "not inside agent profiles")
    directory_chain(prefix, private_from=prefix.parent)
    for p in (prefix.parent, prefix) if prefix.exists() else (prefix.parent,):
        s = p.stat()
        check(s.st_uid == os.getuid() and not (s.st_mode & 0o022), f"require user-owned non-shared directory: {p}")


@contextmanager
def exclusive(parent):
    fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


def operate(args, prefix):
    has_receipt = os.path.lexists(prefix / RECEIPT)
    if not has_receipt and args.action in {"uninstall", "recover"}:
        print("No managed installation; nothing removed.")
        return
    if not has_receipt:
        check(not prefix.exists() or not any(prefix.iterdir()), "unowned nonempty prefix; choose a fresh directory")
    old, current = read_ledger(prefix) if has_receipt else (None, None)
    verify(prefix, old, current)
    if old != current:
        check(args.action == "recover", "interrupted publication: preview and apply 'recover' first")
        publish(prefix, old, current, True, args.apply)
        return
    if args.action == "recover":
        link_changes(prefix, current, current, False)
        print("No pending publication. Unpublished build directories are never adopted; rerun install/update.")
        return
    if args.action == "uninstall":
        publish(prefix, current, None, False, args.apply)
        return
    check(args.action != "update" or current, "not installed; use install")
    files, pins = source()
    key = digest(
        [(k, sha(v)) for k, v in files.items()]
        + list(pins.items())
        + [("interpreter", sys.version + sys.base_prefix), ("recipe", sha(regular(Path(__file__))))]
    )
    selected = sorted(set(args.agent) - {"standalone"}) if args.agent else (current or {}).get("agents", [])
    rebuild = not current or current["source"] != key
    if rebuild:
        release = "release-" + uuid.uuid4().hex
        new = {"release": release, "source": key, "tree": None, "agents": selected}
    else:
        new = {**(current or {}), "agents": selected}
    link_changes(prefix, current, new, False)  # ALL destinations before any write or package download
    if current == new:
        print("No changes.")
        return
    if rebuild:
        origin = "local wheels" if args.wheelhouse else "PyPI wheels"
        print(f"build one isolated core under {prefix}; dependencies: {origin}")
    if not args.apply:
        publish(prefix, current, new, False, False)
        return
    if not has_receipt:
        prefix.mkdir(mode=0o700, exist_ok=True)
        ledger(prefix, None, None)
    if rebuild:
        directory = prefix / new["release"]
        directory.mkdir(mode=0o700)
        try:
            build(directory, files, pins, args.wheelhouse)
            new["tree"] = tree_hash(directory)
            verify(prefix, current, current)  # building can take minutes; do not retire a changed tree
        except BaseException:
            print(f"Unpublished build preserved: {directory}; retry install/update.", file=sys.stderr)
            raise
    publish(prefix, current, new, False, True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("action", choices=("detect", "requirements", "install", "update", "recover", "uninstall"))
    parser.add_argument("--prefix", type=Path, help="dedicated private directory; its parent must already exist")
    parser.add_argument("--agent", choices=(*ADAPTERS, "standalone"), action="append", help="repeat to select adapters")
    parser.add_argument("--wheelhouse", type=Path, help="offline: only use wheels in this directory")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="perform the previewed changes")
    mode.add_argument("--dry-run", action="store_true", help="preview only (the default)")
    args = parser.parse_args(argv)
    try:
        if args.action == "detect":
            detect()
            return 0
        check(
            sys.version_info[:2] in {(3, 12), (3, 14)} and sys.platform in {"linux", "darwin"},
            "requires Python 3.12 or 3.14 on Linux (macOS experimental)",
        )
        if args.action == "requirements":
            print("\n".join(locked_requirements().values()))
            return 0
        check(os.geteuid() != 0, "user install only: do not run as root")
        check(args.prefix, "--prefix is required")
        check(not args.agent or args.action in {"install", "update"}, "--agent is only for install/update")
        check_prefix(args.prefix)
        if args.wheelhouse:
            check(
                args.wheelhouse.is_absolute() and args.wheelhouse.is_dir(), "provide an absolute wheelhouse directory"
            )
        mask = os.umask(0o077)
        try:
            with exclusive(args.prefix.parent):
                operate(args, args.prefix)
        finally:
            os.umask(mask)
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        print(f"Refused: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
