"""Exercise the real harness shell with synthetic runtimes and a no-container double."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def harness(tmp_path: Path) -> tuple[dict[str, str], Path]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    runtime = tmp_path / "runtime"
    (runtime / "bin").mkdir(parents=True)
    runtime_python = runtime / "bin" / "python3"
    runtime_python.write_text(
        f"#!/bin/sh\nprintf '%s\\n' \"$@\" > \"$DOUBLE_PROBE_CALLS\"\nprintf '%s\\n' '{runtime}'\n"
    )
    runtime_python.chmod(0o755)
    (runtime / "bin" / "python").symlink_to(sys.executable)
    home = tmp_path / "home"
    tools = home / ".hermes" / "tools"
    tools.mkdir(parents=True)
    (tools / "python-3.14.synthetic").symlink_to(runtime, target_is_directory=True)
    project = tmp_path / "project"
    (project / "scripts").mkdir(parents=True)
    shutil.copy2(ROOT / "scripts/hermes_contract.sh", project / "scripts/hermes_contract.sh")
    shutil.copytree(ROOT / "spikes/hermes_harness", project / "spikes/hermes_harness")
    old_results = project / "spikes/results"
    old_results.mkdir()
    (old_results / "bl105.json").write_text('{"stale": true}')
    source = tmp_path / "source"
    source.mkdir()
    docker = bin_dir / "docker"
    docker.write_text(
        f"#!{sys.executable}\n"
        "import json, os, pathlib, sys\n"
        "args = sys.argv[1:]\n"
        "with open(os.environ['DOUBLE_CALLS'], 'a') as f: f.write(json.dumps(args) + '\\n')\n"
        "work = next(a.rsplit(':', 1)[0] for a in args if a.endswith(':/work'))\n"
        "env = dict(a.split('=', 1) for a in args if a.startswith('HHM_') and '=' in a)\n"
        "names = {'bl105_yolo.py': 'bl105.json', 'bl105_dispatcher.py': 'bl105_dispatcher.json',\n"
        "         'bl104_bl106_gateway.py': 'bl104_bl106.json'}\n"
        "name = names[pathlib.Path(args[-1]).name]\n"
        "mode = os.environ.get('DOUBLE_MODE', 'ok')\n"
        "if mode == 'missing' or (mode == 'partial' and name == 'bl105_dispatcher.json'): sys.exit(0)\n"
        "out = pathlib.Path(work) / 'out'; out.mkdir(exist_ok=True)\n"
        "doc = {'_provenance': {'run_id': env.get('HHM_RUN_ID', 'old-run'),\n"
        "       'target': env.get('HHM_TARGET', 'all'), 'artifact': name}, 'synthetic': True}\n"
        "if mode == 'stale': doc['_provenance']['run_id'] = 'old-run'\n"
        "if mode == 'wrong_target': doc['_provenance']['target'] = 'bl104'\n"
        "if mode == 'wrong_artifact': doc['_provenance']['artifact'] = 'other.json'\n"
        "data = json.dumps(doc)\n"
        "if mode == 'invalid_json': data = '{bad json'\n"
        "if mode == 'nan': data = data[:-1] + ', \\\"bad\\\": NaN}'\n"
        "if mode == 'duplicate': data = data[:-1] + ', \\\"synthetic\\\": false}'\n"
        "(out / name).write_text(data)\n"
        "if mode == 'extra': (out / 'extra.json').write_text('{bad json')\n"
    )
    docker.chmod(0o755)
    env = {
        **os.environ,
        "HOME": str(home),
        "DOUBLE_PROJECT": str(project),
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "HHM_HERMES_SRC": str(source),
        "HHM_PY_RT": str(runtime),
        "HHM_HERMES_VENV": str(runtime),
        "HHM_RESULTS_ROOT": str(tmp_path / "results"),
        "DOUBLE_CALLS": str(tmp_path / "calls.jsonl"),
        "DOUBLE_PROBE_CALLS": str(tmp_path / "probe-args.txt"),
        "TMPDIR": str(tmp_path),
    }
    return env, bin_dir


def run_harness(env: dict[str, str], *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(Path(env["DOUBLE_PROJECT"]) / "scripts/hermes_contract.sh"), *args],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize(
    "mode",
    ["missing", "partial", "stale", "invalid_json", "wrong_target", "wrong_artifact", "extra", "nan", "duplicate"],
)
def test_invalid_output_fails_even_with_old_checked_in_results(harness: tuple[dict[str, str], Path], mode: str) -> None:
    env, _ = harness
    env["DOUBLE_MODE"] = mode
    proc = run_harness(env, "all")
    assert proc.returncode != 0
    assert not list(Path(env["HHM_RESULTS_ROOT"]).glob("*/manifest.json"))


@pytest.mark.parametrize("args", [("invalid",), ("",), ("bl10",), ("all", "extra")])
def test_invalid_arguments_fail_before_runtime_or_output(
    harness: tuple[dict[str, str], Path], args: tuple[str, ...]
) -> None:
    env, _ = harness
    proc = run_harness(env, *args)
    assert proc.returncode == 2
    assert not Path(env["DOUBLE_CALLS"]).exists()
    assert not Path(env["HHM_RESULTS_ROOT"]).exists()


def test_runtime_lookup_disables_installed_source_bytecode_writes(harness: tuple[dict[str, str], Path]) -> None:
    env, _ = harness
    del env["HHM_HERMES_VENV"]
    proc = run_harness(env, "bl105")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    args = Path(env["DOUBLE_PROBE_CALLS"]).read_text().splitlines()
    assert "-B" in args
    assert "-I" in args


def test_copy_failure_cannot_publish_success(harness: tuple[dict[str, str], Path]) -> None:
    env, bin_dir = harness
    cp = bin_dir / "cp"
    cp.write_text('#!/bin/sh\nprintf "synthetic interrupted copy\\n" >&2\nexit 73\n')
    cp.chmod(0o755)
    proc = run_harness(env, "all")
    assert proc.returncode == 73
    assert "synthetic interrupted copy" in proc.stderr
    assert not list(Path(env["HHM_RESULTS_ROOT"]).glob("*/manifest.json"))


@pytest.mark.parametrize(
    ("target", "scripts", "files"),
    [
        ("bl104", ["bl104_bl106_gateway.py"], ["bl104_bl106.json"]),
        ("bl105", ["bl105_yolo.py", "bl105_dispatcher.py"], ["bl105.json", "bl105_dispatcher.json"]),
        ("bl106", ["bl104_bl106_gateway.py"], ["bl104_bl106.json"]),
        (
            "all",
            ["bl105_yolo.py", "bl105_dispatcher.py", "bl104_bl106_gateway.py"],
            ["bl105.json", "bl105_dispatcher.json", "bl104_bl106.json"],
        ),
    ],
)
def test_exact_targets_produce_exclusive_validated_runs(
    harness: tuple[dict[str, str], Path], target: str, scripts: list[str], files: list[str]
) -> None:
    env, _ = harness
    for _ in range(2):
        proc = run_harness(env, target)
        assert proc.returncode == 0, proc.stdout + proc.stderr
    runs = sorted(Path(env["HHM_RESULTS_ROOT"]).iterdir())
    assert len(runs) == 2
    assert runs[0].name != runs[1].name
    for run in runs:
        manifest = json.loads((run / "manifest.json").read_text())
        assert manifest["run_id"] == run.name
        assert manifest["target"] == target
        assert set(manifest["files"]) == set(files)
        assert {p.name for p in run.glob("*.json")} == {*files, "manifest.json"}
        for name in files:
            doc = json.loads((run / name).read_text())
            assert doc["_provenance"] == {"run_id": run.name, "target": target, "artifact": name}
    calls = [json.loads(line) for line in Path(env["DOUBLE_CALLS"]).read_text().splitlines()]
    assert [Path(args[-1]).name for args in calls] == scripts * 2
    for args in calls:
        assert args[args.index("--network") + 1] == "none"
        assert "--read-only" in args
        assert args[args.index("--cap-drop") + 1] == "ALL"
        assert "no-new-privileges" in args
        mounts = [args[i + 1] for i, arg in enumerate(args) if arg == "-v"]
        assert all(mount.endswith(":ro") for mount in mounts if not mount.endswith(":/work"))
        assert not any(mount.endswith("/.hermes:/work") for mount in mounts)
    assert (Path(env["DOUBLE_PROJECT"]) / "spikes/results/bl105.json").read_text() == '{"stale": true}'
