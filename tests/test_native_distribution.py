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
        "browser/manifest.json",
        "browser/popup.html",
        "browser/popup.js",
        "browser/reader.js",
    }
    manifest = json.loads((ROOT / "distribution/skill-manifest.json").read_bytes())
    assert manifest == {
        "schema": 1,
        "files": {name: hashlib.sha256((PAYLOAD / name).read_bytes()).hexdigest() for name in names},
    }


def commands(filename):
    return re.findall(r"^```sh\n([^\n]+)\n```$", (ROOT / filename).read_text(encoding="utf-8"), re.M)


@pytest.mark.parametrize("agent", TARGETS)
def test_readme_command_installs_real_payload_twice_and_removes(tmp_path, agent):
    pt = commands("README.md")
    assert len(pt) == 3 and pt == commands("README.en.md")
    (cmd,) = (line for line in pt if f" install {agent} " in line)
    assert re.search(r"r=[0-9a-f]{40};", cmd) and "--hostname github.com" in cmd
    home = tmp_path / "private home"
    dest = home / TARGETS[agent] / "skills" / "homemanager-ai"
    home.mkdir(mode=0o700)
    bindir = tmp_path / "bin"
    bindir.mkdir()
    gh = bindir / "gh"
    gh.write_text(
        "#!/usr/bin/env python3\n"
        "import base64, json, os, pathlib, re, sys\n"
        "from urllib.parse import urlsplit\n"
        "args = sys.argv[1:]\n"
        "arg = next((a for a in args if a.startswith('repositories/')), '')\n"
        "u = urlsplit(arg); assert re.fullmatch('ref=[0-9a-f]{40}', u.query)\n"
        "prefix = 'repositories/1473915240/contents/'; assert u.path.startswith(prefix)\n"
        "name = u.path[len(prefix):]; root = pathlib.Path(os.environ['DIST_FIXTURE'])\n"
        "assert '..' not in name and not name.startswith('/')\n"
        "data = (root / name).read_bytes()\n"
        "if name == 'scripts/install_skill.py' and os.environ.get('BREAK_DOWNLOAD'):\n"
        "    data += b'\\n# corrupted\\n'\n"
        "if name == 'scripts/install_skill.py':\n"
        "    assert '-H' in args or '--header' in args  # README raw download of the installer only\n"
        "    sys.stdout.buffer.write(data)\n"
        "else:\n"
        "    assert '-H' not in args and '--header' not in args\n"
        "    encoded = base64.b64encode(data).decode()\n"
        "    json.dump({'encoding': 'base64', 'size': len(data), 'content': encoded}, sys.stdout)\n",
        encoding="utf-8",
    )
    gh.chmod(0o700)
    env = {"PATH": f"{bindir}{os.pathsep}{os.environ['PATH']}", "HOME": str(home), "DIST_FIXTURE": str(ROOT)}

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
