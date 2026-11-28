"""SP01-R2 / R07-c: staged enumeration covers type changes, links and unexpected index states.

Only disposable repositories and invented values. The real gate script is executed as the
pre-commit hook would run it (no arguments: staged mode).
"""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.security.test_sanitization_gate import ROOT, _git, denylist, repo, run

__all__ = ["denylist", "repo"]  # re-exported fixtures

pytestmark = pytest.mark.security

MARKER = "SYS-REAL-7"  # matches the synthetic private denylist pattern, never a real value


def _commit(repo: Path, message: str = "synthetic") -> None:
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", message)


def _staged_status(repo: Path) -> list[str]:
    out = subprocess.run(
        ["git", "diff", "--cached", "--name-status", "--no-renames"],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return [line.split("\t", 1)[0] for line in out.splitlines()]


def _outside(tmp_path: Path, content: str) -> Path:
    target = tmp_path / "outside-scope-target.txt"
    target.write_text(content + "\n")
    return target


def _assert_redacted_failure(r: subprocess.CompletedProcess[str], *hidden: str) -> None:
    assert r.returncode == 2, r.stdout + r.stderr
    combined = r.stdout + r.stderr
    assert "inspection-error" in combined
    assert "sanitization OK" not in combined
    for value in hidden:
        assert value not in combined


def test_regular_file_replaced_by_symlink_fails_closed(repo: Path, denylist: Path, tmp_path: Path) -> None:
    (repo / "f.md").write_text("clean\n")
    _commit(repo)
    target = _outside(tmp_path, MARKER)
    (repo / "f.md").unlink()
    (repo / "f.md").symlink_to(target)
    _git(repo, "add", "f.md")
    assert _staged_status(repo) == ["T"]
    _assert_redacted_failure(run(repo, denylist), "f.md", str(target), MARKER)


def test_symlink_replaced_by_regular_file_is_inspected_from_index(repo: Path, denylist: Path, tmp_path: Path) -> None:
    (repo / "f.md").symlink_to("synthetic-target")
    _commit(repo)
    (repo / "f.md").unlink()
    (repo / "f.md").write_text(MARKER + "\n")
    _git(repo, "add", "f.md")
    assert _staged_status(repo) == ["T"]
    r = run(repo, denylist)
    assert r.returncode == 1, r.stdout + r.stderr
    assert MARKER not in r.stdout + r.stderr and "<redacted>" in r.stdout
    (repo / "f.md").write_text("clean\n")
    _git(repo, "add", "f.md")
    r = run(repo, denylist)
    assert r.returncode == 0 and "sanitization OK (1 item(s) checked)" in r.stdout, r.stdout + r.stderr


def test_added_symlink_is_never_followed_or_approved(repo: Path, denylist: Path, tmp_path: Path) -> None:
    _commit(repo)
    target = _outside(tmp_path, MARKER)
    (repo / "link.md").symlink_to(target)
    _git(repo, "add", "link.md")
    assert _staged_status(repo) == ["A"]
    _assert_redacted_failure(run(repo, denylist), "link.md", str(target), MARKER)
    # A link whose target string is innocuous is still an unsupported entry type.
    (repo / "link.md").unlink()
    (repo / "link.md").symlink_to("clean-target")
    _git(repo, "add", "link.md")
    _assert_redacted_failure(run(repo, denylist))


@pytest.mark.parametrize("change", ["added", "type_change"])
def test_gitlink_entries_are_unsupported(repo: Path, denylist: Path, change: str) -> None:
    (repo / "f.md").write_text("clean\n")
    _commit(repo)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True, check=True).stdout
    path = "module" if change == "added" else "f.md"
    if change == "type_change":
        _git(repo, "rm", "-q", "--cached", "f.md")
    _git(repo, "update-index", "--add", "--cacheinfo", f"160000,{head.strip()},{path}")
    _assert_redacted_failure(run(repo, denylist), path)


@pytest.mark.parametrize("kind", ["missing", "tree"])
def test_unavailable_or_wrong_type_index_object_fails_closed(repo: Path, denylist: Path, kind: str) -> None:
    (repo / "f.md").write_text("clean\n")
    _commit(repo)
    if kind == "missing":
        sha = "1234567890" * 4
    else:
        sha = subprocess.run(
            ["git", "rev-parse", "HEAD^{tree}"], cwd=repo, capture_output=True, text=True, check=True
        ).stdout.strip()
    _git(repo, "update-index", "--add", "--cacheinfo", f"100644,{sha},staged-object.md")
    _assert_redacted_failure(run(repo, denylist), "staged-object.md", sha)


def test_unmerged_index_entries_fail_closed(repo: Path, denylist: Path) -> None:
    (repo / "f.md").write_text("base\n")
    _commit(repo)
    _git(repo, "checkout", "-qb", "other")
    (repo / "f.md").write_text("other\n")
    _commit(repo)
    _git(repo, "checkout", "-q", "main")
    (repo / "f.md").write_text("main\n")
    _commit(repo)
    merge = subprocess.run(["git", "merge", "-q", "other"], cwd=repo, capture_output=True, check=False)
    assert merge.returncode != 0
    assert "U" in _staged_status(repo)
    _assert_redacted_failure(run(repo, denylist), "f.md")


def test_index_content_wins_over_worktree_type(repo: Path, denylist: Path, tmp_path: Path) -> None:
    (repo / "f.md").write_text("clean\n")
    _commit(repo)
    (repo / "f.md").write_text(MARKER + "\n")
    _git(repo, "add", "f.md")
    (repo / "f.md").unlink()
    (repo / "f.md").symlink_to(_outside(tmp_path, "clean"))  # worktree differs; index is regular with finding
    assert run(repo, denylist).returncode == 1
    # Inverse: clean regular file in the worktree, unsupported link in the index.
    (repo / "f.md").unlink()
    (repo / "f.md").symlink_to("clean-target")
    _git(repo, "add", "f.md")
    (repo / "f.md").unlink()
    (repo / "f.md").write_text("clean\n")
    _assert_redacted_failure(run(repo, denylist))


def test_status_and_count_cover_every_inspected_entry(repo: Path, denylist: Path) -> None:
    (repo / "old.md").write_text("old\n")
    (repo / "keep.md").write_text("keep\n")
    (repo / "tool.sh").write_text("#!/bin/sh\n")
    _commit(repo)
    (repo / "old.md").unlink()  # deletion: nothing to inspect
    (repo / "keep.md").write_text("changed\n")  # M
    (repo / "new.md").write_text("new\n")  # A
    (repo / "tool.sh").chmod(0o755)  # mode-only M
    _git(repo, "add", "-A")
    assert sorted(_staged_status(repo)) == ["A", "D", "M", "M"]
    r = run(repo, denylist)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "sanitization OK (3 item(s) checked)" in r.stdout
    # Only deletions: success with zero inspected items is legitimate and explicit.
    _commit(repo)
    _git(repo, "rm", "-q", "new.md")
    r = run(repo, denylist)
    assert r.returncode == 0 and "sanitization OK (0 item(s) checked)" in r.stdout


def test_real_pre_commit_hook_refuses_regular_to_symlink(repo: Path, denylist: Path, tmp_path: Path) -> None:
    (repo / "f.md").write_text("clean\n")
    _commit(repo)  # before installing the hook: the baseline commit is not under test
    hook = repo / ".git/hooks/pre-commit"
    hook.write_bytes((ROOT / "scripts/git-hooks/pre-commit").read_bytes())
    hook.chmod(0o755)
    before = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True, check=True).stdout
    (repo / "f.md").unlink()
    (repo / "f.md").symlink_to(_outside(tmp_path, MARKER))
    _git(repo, "add", "f.md")
    env = {**os.environ, "HHM_PRIVATE_DENYLIST": str(denylist)}
    outcome = subprocess.run(
        ["git", "commit", "-qm", "test: synthetic"], cwd=repo, env=env, capture_output=True, text=True, check=False
    )
    assert outcome.returncode != 0
    assert MARKER not in outcome.stdout + outcome.stderr
    after = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True, check=True).stdout
    assert after == before


def _head(repo: Path) -> str:
    return subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True, check=True
    ).stdout.strip()


@pytest.mark.parametrize("hide", ["local_config", "committed_gitmodules"])
def test_gitlink_hidden_by_submodule_ignore_config_still_fails(repo: Path, denylist: Path, hide: str) -> None:
    """Internal review D1: porcelain diff honoured ignore=all and dropped the gitlink (OK, 0 items)."""
    (repo / "f.md").write_text("clean\n")
    if hide == "committed_gitmodules":
        (repo / ".gitmodules").write_text('[submodule "mod"]\n\tpath = mod\n\turl = ./invalid\n\tignore = all\n')
    _commit(repo)
    if hide == "local_config":
        _git(repo, "config", "diff.ignoreSubmodules", "all")
    _git(repo, "update-index", "--add", "--cacheinfo", f"160000,{_head(repo)},mod")
    _assert_redacted_failure(run(repo, denylist), "mod")


def test_replaced_staged_blob_is_inspected_as_committed(repo: Path, denylist: Path) -> None:
    """Internal review D2: refs/replace made the gate read other bytes than the ones committed."""
    _commit(repo)
    (repo / "f.md").write_text(MARKER + "\n")
    bad = subprocess.run(["git", "hash-object", "-w", "f.md"], cwd=repo, capture_output=True, text=True, check=True)
    good = subprocess.run(
        ["git", "hash-object", "-w", "--stdin"], cwd=repo, input="fine\n", capture_output=True, text=True, check=True
    )
    _git(repo, "replace", bad.stdout.strip(), good.stdout.strip())
    _git(repo, "add", "f.md")
    r = run(repo, denylist)
    assert r.returncode == 1, r.stdout + r.stderr
    assert MARKER not in r.stdout + r.stderr


def test_replaced_head_commit_cannot_empty_the_staged_diff(repo: Path, denylist: Path) -> None:
    """D2 variant: a replacement HEAD whose tree equals the index hid every staged change."""
    (repo / "f.md").write_text("clean\n")
    _commit(repo)
    real_head = _head(repo)
    (repo / "f.md").write_text(MARKER + "\n")
    _git(repo, "add", "f.md")
    staged_tree = subprocess.run(["git", "write-tree"], cwd=repo, capture_output=True, text=True, check=True)
    fake = subprocess.run(
        ["git", "commit-tree", staged_tree.stdout.strip(), "-m", "synthetic replacement"],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    )
    _git(repo, "replace", real_head, fake.stdout.strip())
    r = run(repo, denylist)
    assert r.returncode == 1, r.stdout + r.stderr


def test_history_ignores_replace_objects(repo: Path, denylist: Path) -> None:
    """D2 in --history: the real committed blob is inspected, not its replacement."""
    (repo / "f.md").write_text(MARKER + "\n")
    _commit(repo)
    bad = subprocess.run(["git", "rev-parse", "HEAD:f.md"], cwd=repo, capture_output=True, text=True, check=True)
    good = subprocess.run(
        ["git", "hash-object", "-w", "--stdin"], cwd=repo, input="fine\n", capture_output=True, text=True, check=True
    )
    _git(repo, "replace", bad.stdout.strip(), good.stdout.strip())
    r = run(repo, denylist, "--history")
    assert r.returncode == 1, r.stdout + r.stderr
    assert MARKER not in r.stdout + r.stderr


@pytest.mark.parametrize("layout", ["branch", "packed", "detached"])
def test_missing_head_object_is_not_an_unborn_branch(repo: Path, denylist: Path, layout: str) -> None:
    """A damaged disposable repo must report an inspection error, even with a clean index."""
    _commit(repo)
    oid = _head(repo)
    if layout == "packed":
        _git(repo, "pack-refs", "--all")
    elif layout == "detached":
        _git(repo, "checkout", "--detach", "-q", "HEAD")
    obj = repo / ".git" / "objects" / oid[:2] / oid[2:]
    obj.rename(repo.parent / "unavailable-commit")
    _assert_redacted_failure(run(repo, denylist), oid, str(repo))


@pytest.mark.skipif(os.name != "posix", reason="POSIX refs can contain non-UTF-8 bytes")
def test_unborn_branch_preserves_non_utf8_ref(repo: Path, denylist: Path) -> None:
    ref = os.fsdecode(b"refs/heads/synthetic-\xff")
    _git(repo, "check-ref-format", ref)
    _git(repo, "symbolic-ref", "HEAD", ref)
    (repo / "clean.md").write_text("clean\n")
    _git(repo, "add", "clean.md")
    r = run(repo, denylist)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "sanitization OK (1 item(s) checked)" in r.stdout


def test_first_commit_without_ref_existence_capability(
    repo: Path, denylist: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Simulate only Git's unsupported-option status; delegate all other commands to real Git."""
    real_git = shutil.which("git")
    assert real_git
    shim = tmp_path / "git"
    shim.write_text(
        '#!/bin/sh\nif [ "$1" = show-ref ] && [ "$2" = --exists ]; then\n'
        '  printf "synthetic git diagnostic: %s\\n" "$3" >&2\n  exit 129\nfi\n'
        f'exec {shlex.quote(real_git)} "$@"\n'
    )
    shim.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path) + os.pathsep + os.environ["PATH"])
    (repo / "clean.md").write_text("clean\n")
    _git(repo, "add", "clean.md")
    r = run(repo, denylist)
    _assert_redacted_failure(r, "refs/heads/main", "synthetic git diagnostic", str(repo))
    assert "Git 2.43+" in r.stderr and "show-ref --exists" in r.stderr


def test_unborn_repository_compares_against_empty_tree(repo: Path, denylist: Path) -> None:
    """diff-index needs a base: without HEAD every staged entry is new and still inspected."""
    (repo / "f.md").write_text(MARKER + "\n")
    _git(repo, "add", "f.md")
    assert run(repo, denylist).returncode == 1
    (repo / "f.md").write_text("clean\n")
    _git(repo, "add", "f.md")
    r = run(repo, denylist)
    assert r.returncode == 0 and "sanitization OK (1 item(s) checked)" in r.stdout, r.stdout + r.stderr
