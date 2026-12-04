"""Exercise the operator entry point, never a live agent or user profile."""

import os
import runpy
import shutil
import subprocess
import sys
import tempfile
from functools import partial
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / "homemanager"


@pytest.fixture
def lab():
    artifacts = ROOT / ".ci-artifacts"
    artifacts.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=artifacts) as tmp:
        box = Path(tmp)
        home, tools = box / "test home", box / "bin"
        home.mkdir()
        tools.mkdir()
        runtime = Path(os.getenv("PREVIEW_TEST_PYTHON", sys.executable)).resolve(strict=True)
        (tools / "python3").symlink_to(runtime)
        env = {"HOME": str(home), "TMPDIR": tmp, "PATH": str(tools)}

        # Freeze the distributed inputs, not the development environment. An edit to the
        # live checkout mid-test would legitimately change the installer's generation key.
        repo = box / "cópia extraída"
        installer = ROOT / "scripts/install_preview.py"
        sources, _ = runpy.run_path(str(installer))["source"]()
        for name, data in sources.items():
            path = repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        (repo / "scripts").mkdir()
        shutil.copy2(installer, repo / "scripts")
        (repo / "requirements").mkdir()
        for lock in ROOT.glob("requirements/dev-py3*.lock"):
            shutil.copyfile(lock, repo / "requirements" / lock.name)
        launcher = shutil.copy2(LAUNCHER, repo)

        def run(*args, expect=0, answer="", tty=False):
            invoke = partial(subprocess.run, cwd=box, env=env, text=True, capture_output=True, timeout=180, check=False)
            if tty:
                master, slave = os.openpty()
                try:
                    os.write(master, answer.encode())
                    result = invoke([launcher, *args], stdin=slave)
                finally:
                    os.close(slave)
                    os.close(master)
            else:
                result = invoke([launcher, *args], input=answer)
            assert result.returncode == expect, (result.stdout, result.stderr)
            return result.stdout + result.stderr

        yield box, home, tools, run


def test_install_previews_without_writing(lab):
    _, home, _, run = lab
    output = run("install", answer="sim\n")  # a pipe is not interactive confirmation
    assert "build one isolated core" in output and "--apply" in output
    assert not list(home.iterdir())


def test_menu_cancel_after_real_preview(lab):
    _, home, _, run = lab
    output = run(answer="1\n2\n\n", tty=True)
    assert "Codex" in output and "workspace/.agents/skills" in output and "Cancelado" in output
    assert not list(home.iterdir())


def test_missing_python_gives_actionable_error(lab):
    _, home, tools, run = lab
    (tools / "python3").unlink()
    assert "3.12 ou 3.14 com venv" in run("install", expect=1)
    assert not list(home.iterdir())


def test_unmanaged_prefix_is_not_run_or_overwritten(lab):
    _, home, _, run = lab
    prefix = home / "homemanager-preview"
    cli = prefix / "current/bin/homemanager-ai"
    cli.parent.mkdir(parents=True)
    cli.write_text("#!/bin/sh\nexit 99\n")
    cli.chmod(0o700)
    for command in ("doctor", "demo", "install"):
        flags = ["--apply"] if command == "install" else []
        assert "unowned nonempty prefix" in run(command, *flags, expect=1)
    assert cli.read_text() == "#!/bin/sh\nexit 99\n"


def test_incomplete_offline_source_never_falls_back(lab):
    box, home, _, run = lab
    empty = box / "empty wheels"
    empty.mkdir()
    assert "missing locked local wheel" in run("install", "--wheelhouse", empty, "--apply", expect=1)
    assert not list(home.iterdir())


def test_real_offline_journey(lab):
    selected = os.getenv("PREVIEW_TEST_WHEELHOUSE")
    if not selected:
        pytest.skip("supply the installer's matching wheelhouse for the real offline build")
    box, home, tools, run = lab
    prefix = home / "prévia de teste"
    target = ("--prefix", prefix)
    install = (*target, "--wheelhouse", Path(selected), "--apply")
    # Detection must not start a client, including its version or login commands.
    marker = box / "client-started"
    client = tools / "codex"
    client.write_text(f'#!/bin/sh\n: > "{marker}"\n')
    client.chmod(0o700)
    output = run(*target, "--wheelhouse", Path(selected), tty=True, answer="1\n\nsim\n")
    assert "SIMULADOR | Diagnóstico" in output and "Efeitos físicos: 0" in output
    generation = (prefix / "current").readlink()
    assert not (prefix / "workspace").exists()  # detection is not adapter selection
    assert "No changes." in run("install", *install)
    assert (prefix / "current").readlink() == generation
    assert "SIMULADOR | Diagnóstico" in run("doctor", *target)
    demo = run("demo", *target)
    assert "Ambientes: 6" in demo and "SIMULADOR | Relatório" in demo and "SIMULADOR | Validação" in demo

    agents = ("--agent", "codex", "--agent", "claude", "--agent", "hermes")
    run("update", *agents, *install)
    assert (prefix / "current").readlink() == generation
    for parent in ("workspace/.agents", "workspace/.claude", "hermes-home"):
        skill = prefix / parent / "skills/homemanager-ai/SKILL.md"
        assert skill.samefile(prefix / "current/skills/homemanager-ai/SKILL.md")
    assert "CODEX_HOME" in run("agent", "codex", *target)
    assert "CODEX_HOME" in run(*target, tty=True, answer="3\n2\n")
    assert "não encontrado" in run("agent", "hermes", *target, expect=1)
    assert not marker.exists()
    report = prefix / "workspace/notas.txt"
    report.write_text("manter")
    run("recover", *target, "--dry-run")
    run("uninstall", *target)
    assert (prefix / "current").readlink() == generation
    run("uninstall", *target, "--apply")
    assert not (prefix / "current").is_symlink() and report.read_text() == "manter"
    assert not marker.exists() and list(home.iterdir()) == [prefix]
