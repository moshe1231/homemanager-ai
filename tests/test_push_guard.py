"""Exercise the actual hook without a push or a credential."""

import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / "scripts/git-hooks/pre-push"
REPO = "example-org/synthetic-demo"
URL = f"https://github.com/{REPO}.git"
ZERO = "0" * 40


@pytest.fixture
def checkout(tmp_path):
    env = {"PATH": f"{tmp_path}:/usr/bin:/bin", "HOME": str(tmp_path), "GIT_CONFIG_NOSYSTEM": "1"}

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=tmp_path, env=env, text=True).strip()

    git("init", "-q", "-b", "feat/demo")
    git("-c", "user.name=Demo", "-c", "user.email=demo@example.invalid", "commit", "--allow-empty", "-qm", "demo")
    git("remote", "add", "origin", URL)
    git("config", "--local", "homemanager.privateRepository", REPO)
    gh = tmp_path / "gh"
    gh.write_text('#!/bin/sh\nprintf "%s\\n" "$MOCK_RESULT"\n')
    gh.chmod(0o700)
    return tmp_path, env, git("rev-parse", "HEAD")


@pytest.mark.parametrize(
    ("dest", "visibility", "allowed"),
    [("main", "true", False), ("feat/demo", "false", False), ("feat/demo", "true", True)],
)
def test_guard(checkout, dest, visibility, allowed):
    path, env, sha = checkout
    result = subprocess.run(
        [HOOK, "origin", URL],
        input=f"refs/heads/feat/demo {sha} refs/heads/{dest} {ZERO}\n",
        cwd=path,
        env={**env, "MOCK_RESULT": f"{REPO}:private:{visibility}"},
        text=True,
        capture_output=True,
        check=False,
    )
    assert (result.returncode == os.EX_OK) is allowed
