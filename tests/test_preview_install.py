"""Installer contracts. All files, including fake homes, stay in a disposable checkout subtree."""

import hashlib
import json
import os
import runpy
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/install_preview.py"


@pytest.fixture
def box():
    base = ROOT / ".ci-artifacts"
    base.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        yield Path(tmp)


def test_detect_is_path_only_and_does_not_launch_agent(box):
    marker = box / "executed"
    binary = box / "codex"
    binary.write_text(f'#!/bin/sh\n: > "{marker}"\n')
    binary.chmod(0o700)
    result = subprocess.run(
        [sys.executable, "-IB", str(SCRIPT), "detect"],
        capture_output=True,
        text=True,
        env={"PATH": str(box), "HOME": str(box), "TMPDIR": str(box)},
        cwd=box,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "codex: detected" in result.stdout
    assert "claude: not detected" in result.stdout
    assert not marker.exists()
    assert list(box.iterdir()) == [binary]


@pytest.fixture
def machine(box, monkeypatch):
    # Exercise the real filesystem state machine; substitute only the expensive wheel build.
    ns = runpy.run_path(str(SCRIPT))["main"].__globals__
    repo = box / "repo"
    skill = repo / "skills/homemanager-ai/SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("synthetic v1")
    parent = box / "ancestor/private"
    parent.mkdir(parents=True)
    prefix = parent / "isolated preview"
    builds = []

    def build(directory, inputs, pins, wheelhouse):
        builds.append(directory)
        (directory / "bin").mkdir()
        (directory / "bin/homemanager-ai").write_text("test CLI")
        (directory / ns["SKILL_DIR"]).mkdir(parents=True)
        (directory / ns["SKILL"]).write_bytes(inputs[ns["SKILL"]])

    monkeypatch.setitem(ns, "build", build)
    monkeypatch.setitem(ns, "source", lambda: ({"skills/homemanager-ai/SKILL.md": skill.read_bytes()}, {}))
    monkeypatch.setenv("HOME", str(box / "fake-home"))
    monkeypatch.setenv("HERMES_HOME", str(box / "private-agent-home"))

    def run(action, *flags):
        return ns["main"]([action, "--prefix", str(prefix), *flags])

    return run, prefix, skill, builds, ns


def test_isolated_lifecycle(machine):
    run, prefix, skill, builds, _ = machine
    agents = ("--agent", "codex", "--agent", "claude", "--agent", "hermes")
    assert run("install", *agents, "--dry-run") == 0
    assert not prefix.exists() and not builds
    assert run("install", *agents, "--apply") == 0
    links = [
        prefix / base / "skills/homemanager-ai/SKILL.md"
        for base in ("workspace/.agents", "workspace/.claude", "hermes-home")
    ]
    assert all(p.parent.is_symlink() and not p.is_symlink() for p in links)
    assert all(list(p.parent.iterdir()) == [p] for p in links)
    assert len({p.resolve() for p in links}) == 1
    assert [p.read_text() for p in links] == [skill.read_text()] * 3
    assert (prefix / "current/bin/homemanager-ai").is_file()
    assert run("install", "--apply") == 0
    assert len(builds) == 1
    report = prefix / "workspace/my-report.html"
    report.write_text("keep me")
    sibling = links[0].parent.parent / "another-skill/SKILL.md"
    sibling.parent.mkdir()
    sibling.write_text("not owned")
    skill.write_text("synthetic v2")
    assert run("update", "--apply") == 0
    assert len(builds) == 2 and not builds[0].exists()
    assert all(p.read_text() == "synthetic v2" for p in links)
    assert run("uninstall", "--dry-run") == 0
    assert links[0].exists()
    assert run("uninstall", "--apply") == 0
    assert run("uninstall", "--apply") == 0
    assert not (prefix / "current").is_symlink() and not any(os.path.lexists(p.parent) for p in links)
    assert sibling.read_text() == "not owned"
    assert report.read_text() == "keep me" and not builds[-1].exists()


@pytest.mark.parametrize(
    "collision", ["file", "symlink", "ancestor", "modified_core", "extra_core", "receipt", "traversal"]
)
def test_refuses_before_partial_changes(machine, box, collision):
    run, prefix, _, builds, ns = machine
    assert run("install", "--agent", "codex", "--apply") == 0
    path = prefix / ns["ADAPTERS"]["codex"]
    sentinel = box / "mine"
    sentinel.write_text("unchanged")
    if collision in {"file", "symlink"}:
        path.unlink()
        if collision == "file":
            path.write_text("mine")
        else:
            path.symlink_to(sentinel)
    elif collision == "ancestor":
        path.parents[2].rename(box / "original")
        path.parents[2].symlink_to(box, target_is_directory=True)
    elif collision == "receipt":
        receipt = prefix / ns["RECEIPT"]
        receipt.unlink()
        receipt.symlink_to(sentinel)
    elif collision == "traversal":
        receipt = prefix / ns["RECEIPT"]
        doc = json.loads(receipt.read_text())
        doc["before"]["release"] = doc["after"]["release"] = "../mine"
        receipt.write_text(json.dumps(doc))
    else:
        changed = builds[0] / ("extra" if collision == "extra_core" else ns["SKILL"])
        changed.write_text("mine")
    assert run("uninstall", "--apply") != 0
    assert (prefix / "current").is_symlink() and builds[0].is_dir()
    assert sentinel.read_text() == "unchanged"


@pytest.mark.parametrize("action", ["install", "update", "recover", "uninstall"])
def test_group_writable_grandparent_is_not_trusted(machine, action, capsys):
    run, prefix, _, builds, ns = machine
    if action != "install":
        assert run("install", "--agent", "codex", "--apply") == 0
    receipt = prefix / ns["RECEIPT"]
    saved = receipt.read_bytes() if receipt.exists() else None
    prefix.parent.parent.chmod(0o770)
    assert run(action, "--apply") != 0
    assert "untrusted directory" in capsys.readouterr().err
    if saved:
        assert receipt.read_bytes() == saved and builds[0].exists()
    else:
        assert not prefix.exists()


@pytest.mark.parametrize(
    "profile", ["HERMES_HOME", "CODEX_HOME", "CLAUDE_CONFIG_DIR", ".codex", ".hermes", ".claude", ".agents"]
)
def test_profile_alias_protects_physical_location(machine, monkeypatch, profile):
    run, prefix, _, builds, _ = machine
    home = Path.home()
    home.mkdir()
    alias = home / profile
    alias.symlink_to(prefix.parent, target_is_directory=True)
    if not profile.startswith("."):
        monkeypatch.setenv(profile, str(alias))
    assert run("install", "--apply") != 0
    assert not prefix.exists() and not builds


def test_interrupted_first_receipt_preserves_nonempty_prefix(machine, monkeypatch, capsys):
    run, prefix, _, builds, ns = machine
    with monkeypatch.context() as m:

        def interrupt(src, dst):
            raise OSError("interrupted before receipt rename")

        m.setattr(os, "replace", interrupt)
        assert run("install", "--apply") != 0
    leftovers = {p.name: p.read_bytes() for p in prefix.iterdir()}
    assert leftovers and ns["RECEIPT"] not in leftovers
    for mode in ("--dry-run", "--apply"):
        assert run("recover", mode) != 0
        assert "unowned nonempty prefix" in capsys.readouterr().err
    assert not builds and {p.name: p.read_bytes() for p in prefix.iterdir()} == leftovers


def test_unowned_prefix_is_never_adopted(machine):
    run, prefix, _, builds, _ = machine
    prefix.mkdir()
    (prefix / "user-data").touch()
    assert run("install", "--apply") != 0
    assert not builds and [p.name for p in prefix.iterdir()] == ["user-data"]


@pytest.mark.skipif(sys.platform != "linux", reason="Linux POSIX default ACL")
def test_refuses_inheritable_permissions_before_creating_subtree(machine, monkeypatch):
    run, prefix, _, builds, _ = machine
    listxattr = os.listxattr
    monkeypatch.setattr(os, "listxattr", lambda p: ["system.posix_acl_default"] if p == prefix.parent else listxattr(p))
    assert run("install", "--apply") != 0 and not prefix.exists() and not builds


def test_shared_release_root_blocks_uninstall(machine):
    run, prefix, _, builds, ns = machine
    assert run("install", "--apply") == 0
    builds[0].chmod(0o770)
    receipt = (prefix / ns["RECEIPT"]).read_bytes()
    assert run("uninstall", "--apply") != 0
    assert (prefix / "current").readlink() == Path(builds[0].name)
    assert (prefix / ns["RECEIPT"]).read_bytes() == receipt


def test_new_adapter_collision_blocks_core_update(machine):
    run, prefix, skill, builds, ns = machine
    assert run("install", "--apply") == 0
    skill.write_text("new version")
    path = prefix / ns["ADAPTERS"]["claude"]
    path.parent.mkdir(parents=True)
    path.symlink_to("missing")
    assert run("update", "--agent", "claude", "--apply") != 0 and len(builds) == 1
    assert path.readlink() == Path("missing")


@pytest.mark.parametrize("action", ["install", "update", "recover", "uninstall"])
def test_refuses_old_receipt_without_migrating(machine, action, capsys):
    run, prefix, _, builds, ns = machine
    prefix.mkdir()
    receipt = prefix / ns["RECEIPT"]
    receipt.write_text(json.dumps({"prefix": str(prefix), "before": None, "after": None}))
    receipt.chmod(0o600)
    legacy = prefix / "workspace/.agents/skills/homemanager-ai/SKILL.md"
    legacy.parent.mkdir(parents=True)
    legacy.symlink_to("../../../../current/SKILL.md")
    original = receipt.read_bytes()
    assert run(action, "--apply") != 0
    assert "earlier preview" in capsys.readouterr().err
    assert not builds and receipt.read_bytes() == original and legacy.is_symlink()


def test_changing_selection_reuses_core(machine):
    run, prefix, _, builds, ns = machine
    assert run("install", "--agent", "codex", "--apply") == 0
    assert run("update", "--agent", "hermes", "--agent", "claude", "--apply") == 0
    assert len(builds) == 1
    assert not (prefix / ns["ADAPTERS"]["codex"]).is_symlink() and (prefix / ns["ADAPTERS"]["hermes"]).is_dir()
    assert run("update", "--agent", "standalone", "--apply") == 0
    assert not any((prefix / p).is_symlink() for p in ns["ADAPTERS"].values())


def test_recover_after_interrupted_switch(machine, monkeypatch):
    run, prefix, skill, builds, ns = machine
    assert run("install", "--agent", "codex", "--apply") == 0
    skill.write_text("new version")
    replace = os.replace

    def interrupt(a, b):
        if b == prefix / "current":
            raise OSError("simulated interruption")
        replace(a, b)

    with monkeypatch.context() as m:
        m.setattr(os, "replace", interrupt)
        assert run("update", "--agent", "claude", "--apply") != 0
    assert (prefix / "current" / ns["SKILL"]).read_text() == "synthetic v1"
    assert run("update", "--apply") != 0
    assert run("recover", "--dry-run") == 0 and (prefix / "current" / ns["SKILL"]).read_text() == "synthetic v1"
    assert run("recover", "--apply") == 0 and len(builds) == 2
    assert (prefix / ns["ADAPTERS"]["claude"] / "SKILL.md").read_text() == "new version"
    assert run("recover", "--apply") == 0 and not builds[0].exists()


def test_refuses_retirement_if_old_release_changes_during_build(machine, monkeypatch):
    run, prefix, skill, builds, ns = machine
    assert run("install", "--apply") == 0
    skill.write_text("new version")
    build = ns["build"]

    def concurrent_edit(*args):
        build(*args)
        (builds[0] / "user-notes").write_text("keep")

    monkeypatch.setitem(ns, "build", concurrent_edit)
    assert run("update", "--apply") != 0
    assert (prefix / "current/user-notes").read_text() == "keep"


@pytest.mark.parametrize(
    "invalid", ["html", "unknown", "missing", "digest", "symlink", "directory", "aliased-house", "duplicate"]
)
def test_invalid_offline_inputs_stop_before_build(machine, box, monkeypatch, invalid, capsys):
    run, prefix, skill, builds, ns = machine
    data = b"synthetic bytes"
    pins = {"demo": "demo==1 --hash=sha256:" + hashlib.sha256(data).hexdigest()}
    monkeypatch.setitem(ns, "source", lambda: ({ns["SKILL"]: skill.read_bytes()}, pins))
    wheels = box / "local wheels"
    wheels.mkdir()
    entry = wheels / "demo-1-py3-none-any.whl"
    if invalid == "directory":
        entry.mkdir()
    elif invalid == "symlink":
        target = box / "wheel"
        target.write_bytes(data)
        entry.symlink_to(target)
    elif invalid != "missing":
        entry.write_bytes(b"incorrect digest" if invalid == "digest" else data)
    if invalid == "html":
        (wheels / "index.html").write_text("<html>not a wheel</html>")
    if invalid == "unknown":
        (wheels / "other-1-py3-none-any.whl").write_bytes(data)
    if invalid == "duplicate":
        (wheels / "demo-1-py2-none-any.whl").write_bytes(data)
    if invalid == "aliased-house":
        alias = box / "alias"
        alias.symlink_to(wheels, target_is_directory=True)
        wheels = alias
    for mode in ("--dry-run", "--apply"):
        assert run("install", "--wheelhouse", str(wheels), mode) != 0
        assert "Refused:" in capsys.readouterr().err
        assert not prefix.exists() and not builds


def test_offline_pip_only_receives_hashed_file_urls(box, monkeypatch):
    ns = runpy.run_path(str(SCRIPT))
    groups = (ns["BACKEND"], ns["RUNTIME"])
    pins, wheels = {}, {}
    for name in set.union(*groups):
        data = name.encode()
        pins[name] = f"{name}==1 --hash=sha256:{hashlib.sha256(data).hexdigest()}"
        wheels[name] = (name.replace("-", "_") + "-1-py3-none-any.whl", data)
    requests = []

    class Checked(Exception):
        pass

    def observe(args, *, cwd, env, **kwargs):
        if "install" in args:
            assert "--no-index" in args and "--no-deps" in args and "--require-hashes" in args
            assert "--find-links" not in args and "--index-url" not in args
            assert env["PIP_CONFIG_FILE"] == os.devnull
            lines = args[args.index("-r") + 1].read_text().splitlines()
            group = groups[len(requests)]
            expected = set()
            for name in group:
                filename, data = wheels[name]
                (path,) = cwd.rglob(filename)
                assert path.read_bytes() == data
                expected.add(f"{path.as_uri()} {pins[name].split()[1]}")
            assert set(lines) == expected
            requests.append(lines)
            if len(requests) == 2:
                raise Checked

    monkeypatch.setattr(subprocess, "run", observe)
    with pytest.raises(Checked):
        ns["build"](box, {}, pins, wheels)


def test_export_only_runtime_and_build_pins():
    result = subprocess.run(
        [sys.executable, "-IB", str(SCRIPT), "requirements"], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr
    assert "pydantic==" in result.stdout and "hatchling==" in result.stdout
    assert "pytest==" not in result.stdout and all("--hash=sha256:" in line for line in result.stdout.splitlines())


@pytest.fixture
def sample_checkout(box):
    repo = box / "repo"
    tracked = subprocess.check_output(["git", "ls-files", "--", "src"], cwd=ROOT, text=True).splitlines()
    assert tracked
    skill = "skills/homemanager-ai/SKILL.md"
    for name in (
        *tracked,
        skill,
        "pyproject.toml",
        "README.md",
        "scripts/install_preview.py",
        f"requirements/dev-py3{sys.version_info.minor}.lock",
    ):
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, repo / name)
    return repo, repo / skill


def test_built_wheel_excludes_unreviewed_files(box, sample_checkout):
    repo, _ = sample_checkout
    pkg = repo / "src/hermes_homemanager"
    expected = {p.relative_to(pkg.parent).as_posix() for p in pkg.rglob("*") if p.is_file()}
    # Internal BL-201 research and the approval-ledger slice of ADR-0014 are tracked
    # alongside the domain code, not shipped in the V0. Exempt exactly these source files;
    # an unexpected missing or extra shipped file still fails.
    expected.discard("hermes_homemanager/broker_contract/__init__.py")
    expected.discard("hermes_homemanager/domain/approval_store.py")
    for name in ("operator-notes.txt", "extra.py", "preview_data/unreviewed.json"):
        (pkg / name).write_text("unrelated synthetic file")
    ns = runpy.run_path(str(repo / "scripts/install_preview.py"))
    snapshot, _ = ns["source"]()
    stage = box / "stage"
    for name, data in snapshot.items():
        path = stage / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    subprocess.run([sys.executable, "-IB", "-m", "hatchling", "build", "-t", "wheel"], cwd=stage, check=True)
    (wheel,) = (stage / "dist").glob("*.whl")
    with zipfile.ZipFile(wheel) as z:
        assert {p for p in z.namelist() if ".dist-info/" not in p} == expected


def test_offline_core_from_repository(box, sample_checkout):
    """Opt-in: real wheels for this ABI, real entry point; no network or agent required."""
    selected = os.environ.get("PREVIEW_TEST_WHEELHOUSE")
    if not selected:
        pytest.skip("set PREVIEW_TEST_WHEELHOUSE to a prepared checkout-local wheelhouse")
    wheels = Path(selected).resolve(strict=True)
    assert wheels.is_relative_to(ROOT) and wheels.is_dir()
    repo, source = sample_checkout
    prefix = box / "preview space"
    home = box / "empty-home"
    home.mkdir()
    env = {"HOME": str(home), "TMPDIR": str(box), "PATH": os.defpath, "HERMES_HOME": str(home / "never-read")}

    def run(*args):
        result = subprocess.run(args, check=False, cwd=box, env=env, capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        return result.stdout

    short = box / "p"
    short.symlink_to(Path(sys._base_executable).resolve(strict=True))
    installer = [short, "-IB", repo / "scripts/install_preview.py"]
    options = ["--prefix", prefix, "--wheelhouse", wheels, "--apply"]
    cli = prefix / "current/bin/homemanager-ai"
    run(*installer, "install", *options, "--agent", "codex", "--agent", "claude", "--agent", "hermes")
    for command in ("doctor", "report"):
        output = json.loads(run(cli, command, "--json"))
        assert output["ok"] and output["physical_effects"] == 0
    assert "No changes" in run(*installer, "update", *options)
    assert (
        run(
            prefix / "current/venv/bin/python",
            "-IB",
            "-c",
            "from importlib.util import find_spec; "
            "assert all(find_spec(n) is None for n in ('pytest','hatchling','pip'))",
        )
        == ""
    )
    source.write_bytes(source.read_bytes() + b"\nfixture update\n")
    broken = box / "incomplete-update"
    shutil.copytree(wheels, broken)
    next(broken.glob("pydantic-*.whl")).write_bytes(b"invalid")
    receipt = prefix / ".homemanager-preview-v0.json"
    previous = receipt.read_bytes()
    failed = subprocess.run(
        [*installer, "update", "--prefix", prefix, "--wheelhouse", broken, "--apply"],
        cwd=box,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )
    assert failed.returncode != 0 and "wheel digest mismatch" in failed.stderr
    assert receipt.read_bytes() == previous and len(list(prefix.glob("release-*"))) == 1
    run(*installer, "update", *options)
    assert len(list(prefix.glob("release-*"))) == 1
    for profile in ("workspace/.agents", "workspace/.claude", "hermes-home"):
        adapter = prefix / profile / "skills/homemanager-ai"
        skill = adapter / "SKILL.md"
        assert adapter.is_symlink() and list(adapter.iterdir()) == [skill] and not skill.is_symlink()
        assert skill.read_bytes() == source.read_bytes()
    assert json.loads(run(cli, "report", "--json"))["ok"]
    run(*installer, "uninstall", "--prefix", prefix, "--apply")
    assert not cli.exists() and not list(prefix.glob("release-*")) and not list(home.iterdir())
