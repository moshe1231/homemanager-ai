"""SAN-01..06: the repository sanitization gate itself (OPEN-SOURCE §4, Gate A caveat A12).

Runs the real script against throw-away git repositories with a synthetic denylist. No
private data is used: the denylist literals here are invented.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.security

# Synthetic test vectors are assembled at runtime so that this source file itself never
# contains a literal that looks like a secret or real identifier (keeps the gate and
# third-party scanners quiet without allow markers).
_J = "".join
V_PASSWORD = _J(["pass", "word = 'Abcdefgh1234'"])
V_PRIVKEY = _J(["-----BEGIN RSA ", "PRIVATE KEY-----"])
V_GHTOKEN = _J(["token: gh", "p_", "a" * 36])
V_EMAIL = _J(["ops", "@", "empresa-real.com.br"])
V_LEAK_EMAIL = _J(["leak", "@", "empresa-real.com.br"])
V_IPV4 = _J(["10.20", ".30.40"])
V_TAILNET = _J(["vpn node.tail1234", ".ts.net"])
V_TOTP = _J(["otp", "auth://totp/demo?secret=ABC"])
V_MAC = _J(["mac 0123456789", "ABCDEF"])
V_CPF = _J(["cpf 123.456", ".789-09"])
V_VAULT = _J(["vault", "_0123456789ab"])
ROOT = Path(__file__).resolve().parents[2]
GATE = ROOT / "scripts" / "check_sanitization.py"


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    r = tmp_path / "repo"
    (r / "scripts").mkdir(parents=True)
    _git(r, "init", "-q", "-b", "main")
    _git(r, "config", "user.email", "t@example.com")
    _git(r, "config", "user.name", "t")
    _git(r, "config", "commit.gpgsign", "false")
    (r / "scripts" / "check_sanitization.py").write_bytes(GATE.read_bytes())
    return r


@pytest.fixture
def denylist(tmp_path: Path) -> Path:
    p = tmp_path / "deny.txt"
    p.write_text(
        "# synthetic private denylist\nacme-secret-client\nre:\\bSYS-REAL-\\d+\\b\nrcs:\\bXQZ\\b\n", encoding="utf-8"
    )
    return p


def run(repo: Path, denylist: Path | None, *args: str) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if k != "HHM_PRIVATE_DENYLIST"}
    if denylist is not None:
        env["HHM_PRIVATE_DENYLIST"] = str(denylist)
    return subprocess.run(
        [sys.executable, "scripts/check_sanitization.py", *args],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize(
    ("content", "rule"),
    [
        (V_PASSWORD, "assigned-secret"),
        (V_PRIVKEY, "private-key"),
        (V_GHTOKEN, "github-token"),
        ("mail " + V_EMAIL, "email"),
        ("host " + V_IPV4, "ipv4"),
        (V_TAILNET, "tailnet-host"),
        (V_TOTP, "totp-uri"),
        (V_MAC, "zigbee-mac"),
        (V_CPF, "cpf"),
        (V_VAULT, "hermes-vault-handle"),
    ],
)
def test_san01_generic_rules(repo: Path, denylist: Path, content: str, rule: str) -> None:
    (repo / "f.md").write_text(content + "\n", encoding="utf-8")
    r = run(repo, denylist, "f.md")
    assert r.returncode == 1, r.stdout + r.stderr
    assert rule in r.stdout


def test_san01_allowed_synthetic_values_pass(repo: Path, denylist: Path) -> None:
    (repo / "f.md").write_text(
        "tech@example.com 192.0.2.10 https://hm-a.example.invalid:9443 SYS-DEMO-A XQZT\n", encoding="utf-8"
    )
    r = run(repo, denylist, "f.md")
    assert r.returncode == 0, r.stdout + r.stderr


@pytest.mark.parametrize(
    ("address", "allowed"),
    [
        (_J(["noreply", "@", "github.com"]), True),  # committer GitHub records on web merges
        (_J(["1+someone", "@", "users.noreply.github.com"]), True),
        (_J(["person", "@", "github.com"]), False),
        (_J(["noreply", "@", "github.com.attacker.test"]), False),
        (_J(["noreply", "@", "notgithub.com"]), False),
    ],
)
def test_github_merge_committer_is_the_only_extra_address(
    repo: Path, denylist: Path, address: str, allowed: bool
) -> None:
    (repo / "f.md").write_text(f"committer GitHub <{address}>\n", encoding="utf-8")
    r = run(repo, denylist, "f.md")
    assert (r.returncode == 0) is allowed, r.stdout + r.stderr


@pytest.mark.parametrize("content", ["client ACME-SECRET-CLIENT", "SYS-REAL-42", "code XQZ"])
def test_san02_private_denylist_applies_and_hides_the_match(repo: Path, denylist: Path, content: str) -> None:
    (repo / "f.md").write_text(content + "\n", encoding="utf-8")
    r = run(repo, denylist, "f.md")
    assert r.returncode == 1
    assert "<redacted>" in r.stdout
    assert content.rsplit(maxsplit=1)[-1] not in r.stdout  # the private literal is never echoed


def test_san02_case_sensitive_rule(repo: Path, denylist: Path) -> None:
    (repo / "f.md").write_text("code xqz\n", encoding="utf-8")
    assert run(repo, denylist, "f.md").returncode == 0


def test_san03_fails_closed_without_denylist(repo: Path, tmp_path: Path) -> None:
    (repo / "f.md").write_text("ok\n", encoding="utf-8")
    assert run(repo, None, "f.md").returncode == 2
    r = run(repo, tmp_path / "sensitive-denylist-name.txt", "f.md")
    assert r.returncode == 2
    assert "sensitive-denylist-name" not in r.stderr


def test_san04_binary_files_need_review(repo: Path, denylist: Path) -> None:
    (repo / "img.png").write_bytes(b"\x89PNG\r\n\x1a\n\x00fake")
    (repo / "blob.dat").write_bytes(b"abc\x00def")
    r = run(repo, denylist, "img.png", "blob.dat")
    assert r.returncode == 1 and r.stdout.count("binary-file") == 2
    import hashlib

    digest = hashlib.sha256((repo / "img.png").read_bytes()).hexdigest()
    (repo / "scripts" / "sanitization-binary-allowlist.txt").write_text(
        f"{digest}  img.png  tester  2026-01-01  synthetic reviewed vector\n", encoding="utf-8"
    )
    assert run(repo, denylist, "img.png").returncode == 0


@pytest.mark.parametrize("data", [b"clean" + b"x" * 9000 + b"\x00", b"\xff\xfeopaque"])
def test_opaque_bytes_require_explicit_binary_review(repo: Path, denylist: Path, data: bytes) -> None:
    (repo / "opaque.txt").write_bytes(data)
    r = run(repo, denylist, "opaque.txt")
    assert r.returncode == 1 and "binary-file" in r.stdout
    assert "opaque.txt" not in r.stdout + r.stderr
    assert hashlib.sha256(data).hexdigest() not in r.stdout + r.stderr


def test_binary_review_is_bound_to_exact_path(repo: Path, denylist: Path) -> None:
    data = b"abc\x00def"
    (repo / "one.dat").write_bytes(data)
    (repo / "two.dat").write_bytes(data)
    digest = hashlib.sha256(data).hexdigest()
    (repo / "scripts" / "sanitization-binary-allowlist.txt").write_text(
        f"{digest} one.dat tester 2026-01-01 synthetic vector\n"
    )
    assert run(repo, denylist, "one.dat").returncode == 0
    assert run(repo, denylist, "two.dat").returncode == 1


def test_staged_binary_review_ignores_unstaged_allowlist(repo: Path, denylist: Path) -> None:
    data = b"abc\x00def"
    (repo / "blob.dat").write_bytes(data)
    _git(repo, "add", "blob.dat")
    digest = hashlib.sha256(data).hexdigest()
    (repo / "scripts" / "sanitization-binary-allowlist.txt").write_text(
        f"{digest} blob.dat tester 2026-01-01 synthetic vector\n"
    )
    assert run(repo, denylist).returncode == 1
    _git(repo, "add", "scripts/sanitization-binary-allowlist.txt")
    assert run(repo, denylist).returncode == 0


def test_san05_history_covers_blobs_messages_and_identities(repo: Path, denylist: Path) -> None:
    (repo / "f.md").write_text("SYS-REAL-7\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "add file")
    (repo / "f.md").write_text("clean now\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "mention acme-secret-client")
    _git(repo, "-c", "user.email=" + V_LEAK_EMAIL, "commit", "-q", "--allow-empty", "-m", "empty")
    # the working tree is clean ...
    assert run(repo, denylist, "--all").returncode == 0
    # ... but history is not: removed blob, commit message and author e-mail are all found.
    r = run(repo, denylist, "--history")
    assert r.returncode == 1
    assert "history:" in r.stdout and "f.md" not in r.stdout
    assert V_LEAK_EMAIL not in r.stdout
    assert "<redacted>" in r.stdout


def test_san05_history_exceptions_are_reported_not_hidden(repo: Path, denylist: Path) -> None:
    (repo / "f.md").write_text("SYS-REAL-7\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "x")
    blob = subprocess.run(
        ["git", "rev-parse", "HEAD:f.md"], cwd=repo, capture_output=True, text=True, check=True
    ).stdout.strip()
    (repo / "scripts" / "sanitization-history-exceptions.txt").write_text(f"{blob} 1 private-pattern known\n")
    r = run(repo, denylist, "--history")
    assert r.returncode == 0
    assert "[known" in r.stdout and "1 known history finding" in r.stdout


@pytest.mark.parametrize(
    "entry",
    ["invalid-sha 1 email reason", "{blob} 0 email reason", "{blob} 1 unknown reason", "{blob} 1 private-pattern"],
)
def test_invalid_history_exception_fails_closed(repo: Path, denylist: Path, entry: str) -> None:
    (repo / "f.md").write_text("SYS-REAL-7\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "synthetic")
    blob = subprocess.run(
        ["git", "rev-parse", "HEAD:f.md"], cwd=repo, capture_output=True, text=True, check=True
    ).stdout.strip()
    (repo / "scripts" / "sanitization-history-exceptions.txt").write_text(entry.format(blob=blob) + "\n")
    assert run(repo, denylist, "--history").returncode == 2


def test_history_hash_mask_does_not_exempt_other_path_for_same_blob(repo: Path, denylist: Path) -> None:
    denylist.write_text("c0ffe\n")
    h = "a" * 20 + "c0ffe" + "b" * 39
    content = "demo==1.0 \\\n" + f"    --hash=sha256:{h}\n"
    (repo / "plain.md").write_text(content)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "synthetic")
    (repo / "requirements").mkdir()
    (repo / "requirements/dev-py314.lock").write_text(content)
    (repo / "plain.md").unlink()
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "synthetic lock")
    r = run(repo, denylist, "--history")
    assert r.returncode == 1
    assert "private-literal" in r.stdout


def test_history_inspects_standalone_blob_ref(repo: Path, denylist: Path) -> None:
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "synthetic")
    blob = subprocess.run(
        ["git", "hash-object", "-w", "--stdin"], input=V_PASSWORD, cwd=repo, text=True, capture_output=True, check=True
    ).stdout.strip()
    _git(repo, "update-ref", "refs/tags/synthetic-blob", blob)
    r = run(repo, denylist, "--history")
    assert r.returncode == 1 and "assigned-secret" in r.stdout


def test_history_binary_suffix_cannot_be_hidden_by_blob_deduplication(repo: Path, denylist: Path) -> None:
    (repo / "opaque.png").write_text("ordinary text\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "synthetic binary")
    (repo / "opaque.png").rename(repo / "plain.txt")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "synthetic rename")
    r = run(repo, denylist, "--history")
    assert r.returncode == 1 and "binary-file" in r.stdout


def test_message_invalid_encoding_is_not_silently_replaced(repo: Path, denylist: Path) -> None:
    (repo / "msg").write_bytes(b"clean\xff")
    assert run(repo, denylist, "--message", "msg").returncode == 2


def test_san06_commit_message_mode(repo: Path, denylist: Path, tmp_path: Path) -> None:
    msg = tmp_path / "msg"
    msg.write_text(
        "feat: x\n\nfor acme-secret-client\n# comment acme-secret-client must be inspected\n", encoding="utf-8"
    )
    r = run(repo, denylist, "--message", str(msg))
    assert r.returncode == 1 and r.stdout.count("<redacted>") == 2
    msg.write_text("feat: clean\n", encoding="utf-8")
    assert run(repo, denylist, "--message", str(msg)).returncode == 0


@pytest.mark.parametrize("cleanup", [None, "verbatim"])
def test_r07_real_hook_refuses_secret_in_comment_line(
    repo: Path, denylist: Path, tmp_path: Path, cleanup: str | None
) -> None:
    hook = repo / ".git/hooks/commit-msg"
    hook.write_bytes((ROOT / "scripts/git-hooks/commit-msg").read_bytes())
    hook.chmod(0o755)
    message = tmp_path / "commit-message"
    marker = "acme-secret-client"  # synthetic denylist entry, never a real secret
    message.write_text("test: synthetic commit\n\n# " + marker + "\n")
    args = ["git", "commit", "--allow-empty", "-F", str(message)]
    if cleanup:
        args.append("--cleanup=" + cleanup)
    env = {**os.environ, "HHM_PRIVATE_DENYLIST": str(denylist)}
    outcome = subprocess.run(args, cwd=repo, env=env, capture_output=True, text=True, check=False)
    assert outcome.returncode != 0, "commit-msg must inspect every byte Git may persist"
    assert marker not in outcome.stdout + outcome.stderr
    head = subprocess.run(["git", "rev-parse", "--verify", "HEAD"], cwd=repo, capture_output=True, check=False)
    assert head.returncode != 0, "the hook must prevent publication into even local history"


def test_san06_staged_mode_scans_the_index_not_the_worktree(repo: Path, denylist: Path) -> None:
    (repo / "f.md").write_text("SYS-REAL-1\n", encoding="utf-8")
    _git(repo, "add", "f.md")
    (repo / "f.md").write_text("clean\n", encoding="utf-8")  # worktree clean, index dirty
    assert run(repo, denylist).returncode == 1


def test_inline_allow_marker_cannot_suppress_findings(repo: Path, denylist: Path) -> None:
    content = V_EMAIL + " " + V_PASSWORD + "  <!-- sanitization: " + "allow -->\n"
    (repo / "f.md").write_text(content, encoding="utf-8")
    r = run(repo, denylist, "f.md")
    assert r.returncode == 1
    assert "email" in r.stdout and "assigned-secret" in r.stdout


def _exception(repo: Path, **overrides: object) -> None:
    entry = {
        "path": "f.md",
        "line": 1,
        "rule": "email",
        "match_sha256": hashlib.sha256(V_EMAIL.encode()).hexdigest(),
        "justification": "Invented address in a reviewed test vector",
    }
    entry.update(overrides)
    (repo / "scripts" / "sanitization-exceptions.json").write_text(json.dumps([entry]))


def test_scoped_exception_only_exempts_exact_match(repo: Path, denylist: Path) -> None:
    (repo / "f.md").write_text(V_EMAIL + "\n")
    _exception(repo)
    r = run(repo, denylist, "f.md")
    assert r.returncode == 0
    assert "1 scoped exception(s)" in r.stdout
    (repo / "other.md").write_text(V_EMAIL + "\n")
    assert run(repo, denylist, "other.md").returncode == 1
    (repo / "f.md").write_text(V_EMAIL + " " + V_PASSWORD + "\n")
    r = run(repo, denylist, "f.md")
    assert r.returncode == 1 and "assigned-secret" in r.stdout
    # A different match of the same rule on the same line is not covered, either.
    (repo / "f.md").write_text(V_EMAIL + " " + V_LEAK_EMAIL + "\n")
    assert run(repo, denylist, "f.md").returncode == 1
    (repo / "f.md").write_text(V_EMAIL + " " + V_EMAIL + "\n")
    assert run(repo, denylist, "f.md").returncode == 1


@pytest.mark.parametrize("change", [{"rule": "cpf"}, {"line": 2}, {"match_sha256": "a" * 64}])
def test_scoped_exception_is_bound_to_rule_line_and_digest(
    repo: Path, denylist: Path, change: dict[str, object]
) -> None:
    (repo / "f.md").write_text(V_EMAIL + "\n")
    _exception(repo, **change)
    assert run(repo, denylist, "f.md").returncode == 1


@pytest.mark.parametrize(
    "change",
    [{"justification": " "}, {"path": "*.md"}, {"path": "../f.md"}, {"line": True}, {"rule": "unknown"}],
)
def test_malformed_exception_fails_closed(repo: Path, denylist: Path, change: dict[str, object]) -> None:
    (repo / "clean.md").write_text("clean\n")
    _exception(repo, **change)
    r = run(repo, denylist, "clean.md")
    assert r.returncode == 2
    assert "inspection-error" in r.stderr


def test_staged_scan_uses_staged_exceptions(repo: Path, denylist: Path) -> None:
    (repo / "f.md").write_text(V_EMAIL + "\n")
    _git(repo, "add", "f.md")
    _exception(repo)  # untracked configuration must not approve a staged finding
    assert run(repo, denylist).returncode == 1
    _git(repo, "add", "scripts/sanitization-exceptions.json")
    assert run(repo, denylist).returncode == 0


def test_pip_hash_tokens_do_not_trigger_private_literals(repo: Path, tmp_path: Path) -> None:
    deny = tmp_path / "d.txt"
    deny.write_text("c0ffe\n", encoding="utf-8")
    h = "a" * 20 + "c0ffe" + "b" * 39
    lock = "requirements/dev-py314.lock"
    (repo / "requirements").mkdir()
    (repo / lock).write_text("demo==1.0 \\\n" + f"    --hash=sha256:{h}\n", encoding="utf-8")
    assert run(repo, deny, lock).returncode == 0
    (repo / "x.md").write_text(f"--hash=sha256:{h}\n", encoding="utf-8")
    assert run(repo, deny, "x.md").returncode == 1


@pytest.mark.parametrize(
    ("path", "prefix", "suffix"),
    [
        ("x.lock", "demo==1.0 \\\n    ", ""),
        ("requirements/dev-py314.lock", "", ""),
        ("requirements/dev-py314.lock", "# ", ""),
        ("requirements/dev-py314.lock", "demo==1.0\n    ", ""),
        ("requirements/dev-py314.lock", "demo==1.0 \\\n    ", "_extra"),
        ("requirements/dev-py314.lock", "demo==1.0 \\\n    ", "a"),
        ("requirements/dev-py314.lock", "demo==1.0 \\\n    ", "-extra"),
    ],
)
def test_hash_like_text_outside_lock_context_is_not_masked(
    repo: Path, denylist: Path, path: str, prefix: str, suffix: str
) -> None:
    denylist.write_text("c0ffe\n")
    h = "a" * 20 + "c0ffe" + "b" * 39
    target = repo / path
    target.parent.mkdir(exist_ok=True)
    target.write_text(prefix + f"--hash=sha256:{h}" + suffix + "\n")
    assert run(repo, denylist, path).returncode == 1


def test_lock_hash_mask_preserves_neighboring_findings(repo: Path, denylist: Path) -> None:
    denylist.write_text("c0ffe\n")
    h = "a" * 20 + "c0ffe" + "b" * 39
    (repo / "requirements").mkdir()
    path = "requirements/dev-py314.lock"
    (repo / path).write_text("demo==1.0 \\\n" + f"    --hash=sha256:{h} " + V_PASSWORD + " c0ffe\n")
    r = run(repo, denylist, path)
    assert r.returncode == 1
    assert "assigned-secret" in r.stdout and "private-literal" in r.stdout


@pytest.mark.parametrize("prefix", ["demo==1.0 # ", "demo==1.0 password = ", "demo==1.0 \\\n    # "])
def test_lock_hash_inside_comment_or_assignment_is_not_masked(repo: Path, denylist: Path, prefix: str) -> None:
    denylist.write_text("c0ffe\n")
    h = "a" * 20 + "c0ffe" + "b" * 39
    (repo / "requirements").mkdir()
    path = "requirements/dev-py314.lock"
    (repo / path).write_text(prefix + f"--hash=sha256:{h}\n")
    assert run(repo, denylist, path).returncode == 1


def test_commit_message_cannot_use_lock_hash_mask(repo: Path, denylist: Path) -> None:
    denylist.write_text("c0ffe\n")
    h = "a" * 20 + "c0ffe" + "b" * 39
    msg = repo / "msg"
    msg.write_text("demo==1.0 \\\n" + f"    --hash=sha256:{h}\n")
    assert run(repo, denylist, "--message", str(msg)).returncode == 1


@pytest.mark.parametrize("content", [V_PASSWORD, V_PRIVKEY, V_GHTOKEN, V_EMAIL, V_IPV4, V_TOTP])
def test_diagnostics_only_show_rule_and_counts(repo: Path, denylist: Path, content: str) -> None:
    name = "sensitive-path-name.md"
    (repo / name).write_text(content + "\n")
    r = run(repo, denylist, name)
    assert r.returncode == 1
    output = r.stdout + r.stderr
    assert name not in output
    assert content not in output
    assert "<redacted>" in output
    assert "finding(s)" in output


def test_invalid_private_pattern_does_not_echo_configuration(repo: Path, denylist: Path) -> None:
    denylist.write_text("re:(?P<sensitive-pattern>\n")
    r = run(repo, denylist, "--all")
    assert r.returncode == 2
    assert "sensitive-pattern" not in r.stdout + r.stderr
    assert "Traceback" not in r.stdout + r.stderr


def test_scanner_source_has_no_whole_file_generic_exemption(repo: Path, denylist: Path) -> None:
    path = "scripts/check_sanitization.py"
    assert run(repo, denylist, path).returncode == 0
    with (repo / path).open("a", encoding="utf-8") as stream:
        stream.write("\n# " + V_PASSWORD + "\n")
    r = run(repo, denylist, path)
    assert r.returncode == 1 and "assigned-secret" in r.stdout


@pytest.mark.parametrize("config", ["sanitization-exceptions.json", "sanitization-binary-allowlist.txt"])
def test_unreadable_configuration_fails_closed(repo: Path, denylist: Path, config: str) -> None:
    # A directory deterministically raises on read, including when tests run as root.
    (repo / "scripts" / config).mkdir()
    (repo / "clean.md").write_text("clean\n")
    r = run(repo, denylist, "clean.md")
    assert r.returncode == 2
    assert "inspection-error" in r.stderr
    assert config not in r.stdout + r.stderr


@pytest.mark.parametrize("args", [["--sensitive-argument"], ["--all", "f.md"], ["--history", "f.md"]])
def test_cli_configuration_errors_do_not_echo_arguments(repo: Path, denylist: Path, args: list[str]) -> None:
    (repo / "f.md").write_text("clean\n")
    r = run(repo, denylist, *args)
    assert r.returncode == 2
    assert "sensitive-argument" not in r.stdout + r.stderr
    assert "f.md" not in r.stdout + r.stderr


def test_candidate_symlink_is_not_followed(repo: Path, denylist: Path) -> None:
    (repo / "clean.md").write_text("clean\n")
    (repo / "alias.md").symlink_to("clean.md")
    r = run(repo, denylist, "alias.md")
    assert r.returncode == 2 and "inspection-error" in r.stderr
    assert "alias.md" not in r.stdout + r.stderr


@pytest.mark.parametrize(
    "failure", ["unreadable", "staged-read", "enumeration", "history-read", "message-read", "scan"]
)
def test_inspection_failure_is_closed_and_counted(
    repo: Path,
    denylist: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    failure: str,
) -> None:
    spec = importlib.util.spec_from_file_location("sanitization_gate", GATE)
    assert spec is not None and spec.loader is not None
    gate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gate)
    (repo / "clean.md").write_text("clean\n")
    suspect = "sensitive-candidate-name.md"
    (repo / suspect).write_text("clean\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "synthetic")
    _git(repo, "add", "clean.md")
    if failure == "staged-read":
        (repo / suspect).write_text("changed and staged\n")  # a real staged object whose read fails
        _git(repo, "add", suspect)
    read_bytes = Path.read_bytes
    read_text = Path.read_text
    git = gate.git

    def broken_bytes(path: Path) -> bytes:
        if path.name == suspect:
            raise PermissionError("sensitive exception detail")
        return read_bytes(path)

    def broken_text(path: Path, *args: object, **kwargs: object) -> str:
        if str(path) == suspect:
            raise PermissionError("sensitive exception detail")
        return read_text(path, *args, **kwargs)

    def broken_git(root: Path, *args: str) -> bytes:
        if (
            (failure == "staged-read" and args[:2] == ("cat-file", "blob"))
            or (failure == "enumeration" and args[0] == "ls-files")
            or (failure == "history-read" and args[:2] == ("cat-file", "-p"))
        ):
            raise subprocess.CalledProcessError(1, ["git", suspect], stderr=b"sensitive exception detail")
        return git(root, *args)

    mode = {
        "unreadable": ["clean.md", suspect],
        "staged-read": [],
        "enumeration": ["--all"],
        "history-read": ["--history"],
        "message-read": ["--message", suspect],
        "scan": ["clean.md"],
    }[failure]
    monkeypatch.chdir(repo)
    monkeypatch.setenv("HHM_PRIVATE_DENYLIST", str(denylist))
    monkeypatch.setattr(sys, "argv", ["gate", *mode])
    monkeypatch.setattr(Path, "read_bytes", broken_bytes)
    monkeypatch.setattr(Path, "read_text", broken_text)
    monkeypatch.setattr(gate, "git", broken_git)
    if failure == "scan":

        def broken_scan(*args: object) -> list[object]:
            raise ValueError("sensitive exception detail")

        monkeypatch.setattr(gate, "scan_text", broken_scan)
    assert gate.main() != 0
    out = capsys.readouterr()
    combined = out.out + out.err
    assert "inspection-error" in combined
    assert "sanitization OK" not in combined
    assert suspect not in combined and "sensitive exception detail" not in combined
    if failure == "unreadable":
        assert "1 item(s) checked" in combined
    if failure == "scan":
        assert "0 item(s) checked" in combined
