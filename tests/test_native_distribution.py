"""Guard the shipped files and the copy/paste path, without an account or a network."""

import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PAYLOAD = ROOT / "skills/homemanager-ai"
TARGETS = {"codex": ".agents", "claude": ".claude", "hermes": ".hermes"}


def test_distribution_manifest_matches_the_shipped_skill_and_read_tools():
    names = {
        "SKILL.md",
        "NOTICE.md",
        "references/field-guide.md",
        "scripts/field_report.py",
        "examples/survey.csv",
        "references/portal.md",
        "scripts/compare_reads.py",
        "scripts/hm_browser.py",
    }
    manifest = json.loads((ROOT / "distribution/skill-manifest.json").read_bytes())
    assert manifest == {
        "schema": 1,
        "files": {name: hashlib.sha256((PAYLOAD / name).read_bytes()).hexdigest() for name in names},
    }


RAW = "https://raw.githubusercontent.com/moshe1231/homemanager-ai/"


def commands(filename):
    return re.findall(r"^```sh\n([^\n]+)\n```$", (ROOT / filename).read_text(encoding="utf-8"), re.M)


def install_lines(filename):
    return [line for line in commands(filename) if re.search(r" install (codex|claude|hermes) ", line)]


def test_readme_commands_are_public_pinned_and_identical_in_both_languages():
    pt, en = install_lines("README.md"), install_lines("README.en.md")
    assert len(pt) == 3 and pt == en
    refs = {re.search(r"r=([0-9a-f]{40});", line).group(1) for line in pt}
    digests = {re.search(r"printf '%s  %s\\n' ([0-9a-f]{64}) ", line).group(1) for line in pt}
    assert len(refs) == 1 and len(digests) == 1
    for line in pt:
        assert "gh " not in line and "--proto =https" in line and RAW in line and "shasum -a 256 -c" in line


@pytest.mark.parametrize("agent", TARGETS)
def test_readme_command_installs_real_payload_twice_and_removes(tmp_path, agent):
    (cmd,) = (line for line in install_lines("README.md") if f" install {agent} " in line)
    home = tmp_path / "private home"
    dest = home / TARGETS[agent] / "skills" / "homemanager-ai"
    home.mkdir(mode=0o700)
    bindir = tmp_path / "bin"
    bindir.mkdir()
    curl = bindir / "curl"
    curl.write_text(
        "#!/usr/bin/env python3\n"
        "import os, pathlib, re, sys\n"
        "args = sys.argv[1:]\n"
        "url = args[-1]; prefix = os.environ['RAW']\n"
        "assert url.startswith(prefix) and '=https' in args, args\n"
        "ref, _, name = url[len(prefix):].partition('/')\n"
        "assert re.fullmatch('[0-9a-f]{40}', ref) and '..' not in name and not name.startswith('/')\n"
        "data = (pathlib.Path(os.environ['DIST_FIXTURE']) / name).read_bytes()\n"
        "if name == 'scripts/install_skill.py' and os.environ.get('BREAK_DOWNLOAD'):\n"
        "    data += b'\\n# corrupted\\n'\n"
        "if '-o' in args:\n"
        "    pathlib.Path(args[args.index('-o') + 1]).write_bytes(data)\n"
        "else:\n"
        "    sys.stdout.buffer.write(data)\n",
        encoding="utf-8",
    )
    curl.chmod(0o700)
    env = {
        "PATH": f"{bindir}{os.pathsep}{os.environ['PATH']}",
        "HOME": str(home),
        "DIST_FIXTURE": str(ROOT),
        "RAW": RAW,
        "HOMEMANAGER_AI_SKIP_BROWSER": "1",
    }

    def invoke(line, *, corrupt=False):
        run_env = {**env, "BREAK_DOWNLOAD": "1"} if corrupt else env
        return subprocess.run(["sh", "-c", line], check=False, env=run_env, capture_output=True, text=True, timeout=30)

    assert invoke(cmd, corrupt=True).returncode != 0 and not dest.exists()
    for _ in range(2):
        result = invoke(cmd)
        assert result.returncode == 0, result.stderr
        for name in json.loads((ROOT / "distribution/skill-manifest.json").read_bytes())["files"]:
            assert (dest / name).read_bytes() == (PAYLOAD / name).read_bytes()
    assert invoke(cmd.replace(f" install {agent} ", f" uninstall {agent} ")).returncode == 0
    assert not dest.exists()
