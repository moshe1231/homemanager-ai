"""Installer contracts. All files, including fake homes, stay in a disposable checkout subtree."""

import json
import os
import runpy
import shutil
import subprocess
import sys
import tempfile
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
    prefix = box / "isolated preview"
    builds = []

    def build(directory, inputs, pins, wheelhouse):
        builds.append(directory)
        (directory / "bin").mkdir()
        (directory / "bin/homemanager-ai").write_text("test CLI")
        (directory / "SKILL.md").write_bytes(inputs["skills/homemanager-ai/SKILL.md"])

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
    assert [p.read_text() for p in links] == [skill.read_text()] * 3
    assert (prefix / "current/bin/homemanager-ai").is_file()
    assert run("install", "--apply") == 0
    assert len(builds) == 1
    report = prefix / "workspace/my-report.html"
    report.write_text("keep me")
    skill.write_text("synthetic v2")
    assert run("update", "--apply") == 0
    assert len(builds) == 2 and not builds[0].exists()
    assert all(p.read_text() == "synthetic v2" for p in links)
    assert run("uninstall", "--dry-run") == 0
    assert links[0].exists()
    assert run("uninstall", "--apply") == 0
    assert run("uninstall", "--apply") == 0
    assert not (prefix / "current").is_symlink() and not any(p.is_symlink() for p in links)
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
        changed = builds[0] / ("extra" if collision == "extra_core" else "SKILL.md")
        changed.write_text("mine")
    assert run("uninstall", "--apply") != 0
    assert (prefix / "current").is_symlink() and builds[0].is_dir()
    assert sentinel.read_text() == "unchanged"


def test_unowned_prefix_is_never_adopted(machine):
    run, prefix, _, builds, _ = machine
    prefix.mkdir()
    (prefix / "user-data").touch()
    assert run("install", "--apply") != 0
    assert not builds and [p.name for p in prefix.iterdir()] == ["user-data"]


def test_new_adapter_collision_blocks_core_update(machine):
    run, prefix, skill, builds, ns = machine
    assert run("install", "--apply") == 0
    skill.write_text("new version")
    path = prefix / ns["ADAPTERS"]["claude"]
    path.parent.mkdir(parents=True)
    path.symlink_to("missing")
    assert run("update", "--agent", "claude", "--apply") != 0 and len(builds) == 1
    assert path.readlink() == Path("missing")


def test_changing_selection_reuses_core(machine):
    run, prefix, _, builds, ns = machine
    assert run("install", "--agent", "codex", "--apply") == 0
    assert run("update", "--agent", "hermes", "--agent", "claude", "--apply") == 0
    assert len(builds) == 1
    assert not (prefix / ns["ADAPTERS"]["codex"]).is_symlink() and (prefix / ns["ADAPTERS"]["hermes"]).is_file()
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
    assert (prefix / "current/SKILL.md").read_text() == "synthetic v1"
    assert run("update", "--apply") != 0
    assert run("recover", "--dry-run") == 0 and (prefix / "current/SKILL.md").read_text() == "synthetic v1"
    assert run("recover", "--apply") == 0 and len(builds) == 2
    assert (prefix / ns["ADAPTERS"]["claude"]).read_text() == "new version"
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


def test_export_only_runtime_and_build_pins():
    result = subprocess.run(
        [sys.executable, "-IB", str(SCRIPT), "requirements"], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr
    assert "pydantic==" in result.stdout and "hatchling==" in result.stdout
    assert "pytest==" not in result.stdout and all("--hash=sha256:" in line for line in result.stdout.splitlines())


def test_offline_core_from_repository(box):
    """Opt-in: real wheels for this ABI, real entry point; no network or agent required."""
    selected = os.environ.get("PREVIEW_TEST_WHEELHOUSE")
    if not selected:
        pytest.skip("set PREVIEW_TEST_WHEELHOUSE to a prepared checkout-local wheelhouse")
    wheels = Path(selected).resolve(strict=True)
    assert wheels.is_relative_to(ROOT) and wheels.is_dir()
    repo = box / "repo"
    for name in (
        "pyproject.toml",
        "README.md",
        "scripts/install_preview.py",
        f"requirements/dev-py3{sys.version_info.minor}.lock",
    ):
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, repo / name)
    shutil.copytree(
        ROOT / "src/hermes_homemanager", repo / "src/hermes_homemanager", ignore=shutil.ignore_patterns("__pycache__")
    )
    source = repo / "skills/homemanager-ai/SKILL.md"
    source.parent.mkdir(parents=True)
    source.write_bytes((ROOT / source.relative_to(repo)).read_bytes())
    prefix = box / "preview space"
    home = box / "empty-home"
    home.mkdir()
    env = {"HOME": str(home), "TMPDIR": str(box), "PATH": os.defpath, "HERMES_HOME": str(home / "never-read")}

    def run(*args):
        result = subprocess.run(args, check=False, cwd=box, env=env, capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        return result.stdout

    installer = [sys.executable, "-IB", repo / "scripts/install_preview.py"]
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
    run(*installer, "update", *options)
    assert len(list(prefix.glob("release-*"))) == 1
    assert (prefix / "workspace/.agents/skills/homemanager-ai/SKILL.md").read_bytes() == source.read_bytes()
    assert json.loads(run(cli, "report", "--json"))["ok"]
    run(*installer, "uninstall", "--prefix", prefix, "--apply")
    assert not cli.exists() and not list(prefix.glob("release-*")) and not list(home.iterdir())
