"""Install only the native HomeManager AI skill (Linux/macOS, Python 3.9+).

Install/update downloads the pinned public revision over HTTPS with curl and checks
every file against the manifest. Uninstall uses the local receipt and must name the
installed revision. The receipt detects
drift, not forgery by the installing user. The lock serializes installer processes;
do not edit the skill during a change. An interrupted transaction is left for
inspection rather than automatically overwriting or deleting a possible backup.
"""

import argparse
import fcntl
import glob
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

REPO_ID = 1473915240
RAW = "https://raw.githubusercontent.com/moshe1231/homemanager-ai"
SKILL = "homemanager-ai"
MANIFEST = "distribution/skill-manifest.json"
ORIGINAL = ("SKILL.md", "scripts/field_report.py", "references/field-guide.md", "examples/survey.csv", "NOTICE.md")
PREVIOUS = (
    *ORIGINAL,
    "browser/manifest.json",
    "browser/reader.js",
    "browser/popup.js",
    "browser/popup.html",
    "scripts/compare_reads.py",
    "references/portal.md",
)
FILES = (
    *ORIGINAL,
    "scripts/compare_reads.py",
    "scripts/hm_browser.py",
    "references/portal.md",
)
PLAYWRIGHT = "1.65.2"
RECEIPT = ".homemanager-skill-receipt.json"


class Refused(ValueError):
    """An artifact or transition cannot be verified."""


def require(condition, message):
    if not condition:
        raise Refused(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def strict_object(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON key")
    return obj


def metadata(data, fields, filenames=FILES):
    require(len(data) <= 4096, "oversize metadata")
    try:
        obj = json.loads(data.decode("utf-8"), object_pairs_hook=strict_object)
    except RecursionError as exc:
        raise Refused("nested metadata") from exc
    require(
        isinstance(obj, dict)
        and set(obj) == {"schema", "files", *fields}
        and type(obj["schema"]) is int
        and obj["schema"] == 1,
        "invalid metadata",
    )
    hashes = obj["files"]
    require(
        isinstance(hashes, dict)
        and set(hashes) == set(filenames)
        and all(isinstance(h, str) and re.fullmatch(r"[0-9a-f]{64}", h) for h in hashes.values()),
        "invalid file manifest",
    )
    return obj


def fetch(curl, name, ref):
    # Raw file bytes over HTTPS only (redirects included); the manifest digest decides.
    result = subprocess.run(
        [
            curl,
            "-fsSL",
            "--proto",
            "=https",
            "--proto-redir",
            "=https",
            "--retry",
            "2",
            "--max-time",
            "120",
            "--max-filesize",
            "1000000",
            f"{RAW}/{ref}/{name}",
        ],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        timeout=150,
        check=False,
    )
    require(result.returncode == 0, f"could not download {name} at {ref}")
    require(0 < len(result.stdout) <= 1_000_000, f"invalid response for {name}")
    return result.stdout


def download(agent, ref):
    search = os.pathsep.join(p for p in os.get_exec_path() if os.path.isabs(p))
    curl = search and shutil.which("curl", path=search)
    require(curl, "curl is required on an absolute PATH entry")
    hashes = metadata(fetch(curl, MANIFEST, ref), ())["files"]
    payload = {}
    for name in FILES:
        data = fetch(curl, f"skills/{SKILL}/{name}", ref)
        require(sha(data) == hashes[name], f"digest mismatch: {name}")
        payload[name] = data
    return {"schema": 1, "repo_id": REPO_ID, "agent": agent, "ref": ref, "files": hashes}, payload


def destination(agent):
    home = Path(os.environ.get("HOME", ""))
    base = {
        "codex": home / ".agents",
        "claude": os.environ.get("CLAUDE_CONFIG_DIR") or home / ".claude",
        "hermes": os.environ.get("HERMES_HOME") or home / ".hermes",
    }[agent]
    base = Path(base)
    require(
        base.is_absolute() and base.anchor == "/" and base != Path("/") and ".." not in base.parts,
        "require an absolute native agent home without traversal",
    )
    return base / "skills" / SKILL


def write_skill(directory, receipt, payload):
    directory.mkdir(mode=0o700)
    for name, data in {**payload, RECEIPT: (json.dumps(receipt, sort_keys=True) + "\n").encode()}.items():
        path = directory / name
        path.parent.mkdir(mode=0o700, exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)


def darwin_acl(path, info, persistent):
    # ACL grants on macOS can exceed POSIX mode bits. Use the OS metadata reader;
    # no listing of children. A missing read-security right can hide ACL entries.
    require(os.access(path, 1 << 19), f"cannot inspect ACL: {path}")  # Darwin _RPERM_OK
    folder = stat.S_ISDIR(info.st_mode)
    name = "." if folder else path.name
    result = subprocess.run(
        ["/bin/ls", "-lde", "-D", "%s", name],
        cwd=path if folder else path.parent,
        env={"LC_ALL": "C"},
        capture_output=True,
        timeout=10,
        check=False,
    )
    header, newline, entries = result.stdout.partition(b"\n")
    mode = stat.filemode(info.st_mode).encode()
    fields = re.fullmatch(mode + rb"([ +@]) +\d+ +[!-~]+ +[!-~]+ +\d+ +-?\d+ " + re.escape(os.fsencode(name)), header)
    if result.returncode or result.stderr or not newline or fields is None:
        raise Refused(f"unrecognized ACL listing: {path}")
    if entries:
        require(
            persistent and fields[1] in (b"+", b"@") and entries == b" 0: group:everyone deny delete\n",
            f"untrusted ACL: {path}",
        )
    else:
        require(fields[1] != b"+", f"incomplete ACL listing: {path}")


def trusted_dir(path, private, *, retiring=False):
    info = path.lstat()
    sticky = not private and info.st_uid == 0 and info.st_mode & stat.S_ISVTX
    require(
        stat.S_ISDIR(info.st_mode)
        and info.st_uid in ({os.getuid()} if private else {0, os.getuid()})
        and (not info.st_mode & 0o022 or sticky),
        f"untrusted directory: {path}",
    )
    if sys.platform == "darwin":
        darwin_acl(path, info, not retiring)
    return info


def prepare_parent(dest, create):
    base = dest.parent.parent
    for path in reversed(dest.parents):
        try:
            trusted_dir(path, path.is_relative_to(base))
        except FileNotFoundError:
            if not create:
                return False
            path.mkdir(mode=0o700, exist_ok=True)
            trusted_dir(path, True)
    return True


@contextmanager
def locked(parent):
    fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


def installed(dest, agent):
    if not os.path.lexists(dest):
        return None
    # Account for directories too: an empty foreign directory is not ours to remove.
    trusted_dir(dest, True, retiring=True)
    # Only these two exact layouts may be retired. Never trust path names from a receipt.
    names = (
        FILES
        if os.path.lexists(dest / "scripts/hm_browser.py")
        else PREVIOUS
        if os.path.lexists(dest / "browser")
        else ORIGINAL
    )
    paths = [Path(name) for name in (*names, RECEIPT)]
    for subdir in sorted({p.parent for p in paths}):
        folder = dest / subdir
        info = trusted_dir(folder, True, retiring=True)
        require(info.st_mode & 0o700 == 0o700, f"cannot retire directory: {folder}")
        expected = {p.relative_to(subdir).parts[0] for p in paths if p.is_relative_to(subdir)}
        require({p.name for p in folder.iterdir()} == expected, f"unexpected contents: {folder}")
    for path in paths:
        info = (dest / path).lstat()
        require(
            stat.S_ISREG(info.st_mode)
            and info.st_uid == os.getuid()
            and info.st_nlink == 1
            and not info.st_mode & 0o022,
            f"untrusted installed file: {path}",
        )
        if sys.platform == "darwin":
            darwin_acl(dest / path, info, False)
    with (dest / RECEIPT).open("rb") as stream:
        receipt = metadata(stream.read(4097), ("repo_id", "agent", "ref"), names)
    require(
        type(receipt["repo_id"]) is int
        and receipt["repo_id"] == REPO_ID
        and receipt["agent"] == agent
        and isinstance(receipt["ref"], str)
        and re.fullmatch(r"[0-9a-f]{40}", receipt["ref"]),
        "invalid installation receipt",
    )
    for name in names:
        digest = hashlib.sha256()
        with (dest / name).open("rb") as stream:
            for block in iter(lambda: stream.read(65536), b""):
                digest.update(block)
        require(receipt["files"][name] == digest.hexdigest(), f"installed file changed: {name}")
    return receipt


def change(dest, work, current, receipt, payload):
    # A fixed exclusive transaction directory doubles as a stop marker after interruption.
    work.mkdir(mode=0o700)
    stage, previous = work / "new", work / "previous"
    try:
        if receipt is not None:
            write_skill(stage, receipt, payload)
        if current is not None:
            dest.rename(previous)
        if receipt is not None:
            try:
                stage.rename(dest)
            except OSError:
                if current is not None and not os.path.lexists(dest):
                    previous.rename(dest)
                raise
        if current is not None:
            # Unlink only known names. Never recursively delete a user's old skill.
            layout = set(current["files"])
            names = FILES if layout == set(FILES) else PREVIOUS if layout == set(PREVIOUS) else ORIGINAL
            for name in (*names, RECEIPT):
                (previous / name).unlink()
            for parent in {Path(name).parent for name in names} - {Path(".")}:
                (previous / parent).rmdir()
            previous.rmdir()
    finally:
        if stage.exists():
            shutil.rmtree(stage)  # only our unpublished staging tree
        if not os.path.lexists(previous):
            work.rmdir()


def find_browsers():
    """Installed Chromium-family browsers, best candidate first (newest Playwright build first)."""
    home = Path(os.environ.get("HOME") or str(Path.home()))
    caches = (
        home / ".cache/ms-playwright",  # Linux
        home / "Library/Caches/ms-playwright",  # macOS
    )
    builds = []
    for cache in caches:
        for pattern in (
            "chromium-*/chrome-linux*/chrome",
            "chromium-*/chrome-mac*/Chromium.app/Contents/MacOS/Chromium",
            "chromium-*/chrome-mac*/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
        ):
            builds.extend(glob.glob(str(cache / pattern)))
    builds.sort(key=lambda p: os.stat(p).st_mtime, reverse=True)
    # Google Chrome ships its own sandbox support (on Ubuntu 23.10+ an AppArmor profile).
    system = (
        "/opt/google/chrome/chrome",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
    )
    seen = []
    for path in (*builds, *system):
        if os.path.isfile(path) and os.access(path, os.X_OK) and path not in seen:
            seen.append(path)
    return seen


def venv_interpreter():
    """Playwright needs Python 3.10+; the installer itself also runs on 3.9."""
    if sys.version_info >= (3, 10):  # noqa: UP036 -- the installer must still start on macOS Python 3.9
        return sys.executable
    search = os.pathsep.join(p for p in os.get_exec_path() if os.path.isabs(p))
    for minor in range(20, 9, -1):
        found = shutil.which(f"python3.{minor}", path=search)
        if found:
            return found
    return None


def write_browser_config(config, executable):
    fd = os.open(config, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        stream.write(json.dumps({"executable": executable} if executable else {}, sort_keys=True) + "\n")


def browser_home():
    return Path(os.environ.get("HOME") or str(Path.home())) / ".homemanager-ai"


def browser_setup(dest):
    if os.environ.get("HOMEMANAGER_AI_SKIP_BROWSER") == "1":
        return "browser setup skipped (HOMEMANAGER_AI_SKIP_BROWSER=1)"
    home = browser_home()
    venv = home / "venv"
    python = venv / "bin" / "python"
    try:
        home.mkdir(mode=0o700, exist_ok=True)
        env = {**os.environ, "PIP_DISABLE_PIP_VERSION_CHECK": "1", "PIP_NO_INPUT": "1"}
        recent = (
            python.is_file()
            and subprocess.run(
                [str(python), "-c", "import sys; print(sys.version_info >= (3, 10))"],
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            ).stdout.strip()
            == "True"
        )
        if not recent:
            base = venv_interpreter()
            if base is None:
                return (
                    "browser setup incomplete: the browser needs Python 3.10 or newer "
                    "(macOS: install it from https://www.python.org/downloads/), then run this command again"
                )
            subprocess.run([base, "-m", "venv", "--clear", str(venv)], check=True, timeout=240, capture_output=True)
        probe = subprocess.run(
            [str(python), "-c", "import importlib.metadata as m; print(m.version('playwright'))"],
            capture_output=True,
            text=True,
            timeout=60,
            env=env,
            check=False,
        )
        if probe.stdout.strip() != PLAYWRIGHT:
            subprocess.run(
                [str(python), "-m", "pip", "install", "-q", "--disable-pip-version-check", f"playwright=={PLAYWRIGHT}"],
                check=True,
                timeout=900,
                capture_output=True,
                env=env,
            )
        candidates = find_browsers()
        if not candidates:
            subprocess.run(
                [str(python), "-m", "playwright", "install", "chromium"],
                check=True,
                timeout=900,
                capture_output=True,
                env=env,
            )
            candidates = find_browsers()
        config = home / "browser.json"
        check = None
        for executable in candidates or [None]:
            write_browser_config(config, executable)
            check = subprocess.run(
                [str(python), str(dest / "scripts/hm_browser.py"), "selftest"],
                env={**env, "HOMEMANAGER_AI_HOME": str(home), "HOMEMANAGER_AI_REEXEC": "1"},
                capture_output=True,
                text=True,
                timeout=180,
                check=False,
            )
            if check.returncode == 0 and '"ok": true' in check.stdout:
                return f"browser ready: {executable or 'Playwright default'} ({home})"
        return (
            "browser setup incomplete: "
            + (check.stdout or check.stderr).strip()[:160]
            + " (the browser sandbox is required and no isolation setting was changed;"
            + " see 'Se o navegador nao abrir' in the README)"
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return f"browser setup incomplete: {exc}"


def run(action, agent, ref):
    dest = destination(agent)
    receipt, payload = download(agent, ref) if action == "install" else (None, None)
    if not prepare_parent(dest, action == "install"):
        return f"not installed: {dest}"
    with locked(dest.parent):
        work = dest.parent / f".{SKILL}.transaction"
        require(not os.path.lexists(work), f"inspect unfinished transaction: {work}")
        current = installed(dest, agent)
        if action == "uninstall" and current is not None:
            require(current["ref"] == ref, "installed revision differs from --ref")
        if current == receipt:
            if action == "install":
                return f"unchanged: {dest}\n{browser_setup(dest)}"
            return f"unchanged: {dest}"
        if current and receipt:
            require(current["ref"] != ref, "content changed at the same revision")
        change(dest, work, current, receipt, payload)
    if action == "uninstall":
        return f"uninstalled: {dest} (kept {browser_home()} with the browser profile and venv)"
    return f"{action}ed: {dest}\n{browser_setup(dest)}"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("install", "uninstall"))
    parser.add_argument("agent", choices=("codex", "claude", "hermes"))
    parser.add_argument("--ref", required=True, help="full immutable commit SHA (40 hex digits)")
    args = parser.parse_args(argv)
    try:
        require(re.fullmatch(r"[0-9a-fA-F]{40}", args.ref), "--ref must be 40 hexadecimal digits")
        print(run(args.action, args.agent, args.ref.lower()))
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    os.umask(0o077)
    sys.exit(main())
