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
    gh.write_text(
        "#!/bin/sh\n"
        '[ "$1:$2:$3:$4:$5" = "api:--hostname:github.com:repos/example-org/synthetic-demo:--jq" ] || exit 22\n'
        'printf "%s\\n" "$MOCK_RESULT"\nexit "${MOCK_STATUS:-0}"\n'
    )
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


@pytest.mark.parametrize("case", ["api_error", "wrong_remote", "wrong_url", "delete", "non_fast_forward"])
def test_push_refusals(checkout, case):
    path, env, sha = checkout
    ref = "refs/heads/feat/demo"
    remote = "other" if case == "wrong_remote" else "origin"
    url = URL + ".invalid" if case == "wrong_url" else URL
    old = ZERO
    if case == "non_fast_forward":
        subprocess.run(
            [
                "git",
                "-c",
                "user.name=Demo",
                "-c",
                "user.email=demo@example.invalid",
                "commit",
                "--allow-empty",
                "-qm",
                "next",
            ],
            cwd=path,
            env=env,
            check=True,
        )
        old = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=path, env=env, text=True).strip()
    source = f"(delete) {ZERO}" if case == "delete" else f"{ref} {sha}"
    result = subprocess.run(
        [HOOK, remote, url],
        input=f"{source} {ref} {old}\n",
        cwd=path,
        text=True,
        env={**env, "MOCK_RESULT": f"{REPO}:private:true", "MOCK_STATUS": "5" if case == "api_error" else "0"},
        capture_output=True,
        check=False,
    )
    assert result.returncode != 0
