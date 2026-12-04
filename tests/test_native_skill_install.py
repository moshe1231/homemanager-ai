"""Offline CLI contracts: a private HOME and an allowlist-only gh on an otherwise empty PATH."""

import fcntl
import hashlib
import json
import os
import runpy
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/install_skill.py"
REPO = "repositories/1473915240/contents/"
MANIFEST = "distribution/skill-manifest.json"
ORIGINAL = ("SKILL.md", "scripts/field_report.py", "references/field-guide.md", "examples/survey.csv", "NOTICE.md")
PREVIOUS = (
    *ORIGINAL,
    "browser/manifest.json",
    "browser/reader.js",
    "browser/popup.js",
    "browser/popup.html",
    "scripts/compare_reads.py",
    "references/portal.md",
)
FILES = (*ORIGINAL, "scripts/compare_reads.py", "scripts/hm_browser.py", "references/portal.md")
V1, V2 = "a" * 40, "b" * 40

# Reject every non-raw request and any URL outside the pinned test fixture. No network client.
GH = """\
import base64, json, os, sys
from pathlib import Path
root = Path(os.environ['FIXTURE'])
args = sys.argv[1:]
with (root / 'calls').open('a') as log:
    print(json.dumps(args), file=log)
assert args.pop(0) == 'api' and args.count('--hostname') == 1
assert args.pop(args.index('--hostname') + 1) == 'github.com'
args.remove('--hostname')
assert '-H' not in args and '--header' not in args
assert len(args) == 1
index = json.loads((root / 'index').read_bytes())
data = (root / index[args[0]]).read_bytes()
if os.environ.get('CORRUPT') and os.environ['CORRUPT'] + '?ref=' in args[0]:
    data += b'corrupt'
size = len(data) + (1 if os.environ.get('LIE_SIZE') and os.environ['LIE_SIZE'] + '?ref=' in args[0] else 0)
json.dump({'encoding': 'base64', 'size': size, 'content': base64.b64encode(data).decode()}, sys.stdout)
"""


def sha(data):
    return hashlib.sha256(data).hexdigest()


class NativeSkillInstall(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="native skill ")
        self.addCleanup(tmp.cleanup)
        self.box = Path(tmp.name).resolve()
        self.home = self.box / "user home"
        self.home.mkdir()
        bin_dir = self.box / "bin"
        bin_dir.mkdir()
        self.gh = bin_dir / "gh"
        self.gh.write_text(f"#!{sys.executable} -I\n{GH}")
        self.gh.chmod(0o700)
        self.env = {
            "PATH": str(bin_dir),
            "HOME": str(self.home),
            "FIXTURE": str(self.box),
            "HOMEMANAGER_AI_SKIP_BROWSER": "1",
        }
        self.payload = {name: f"synthetic: {name}\n".encode() for name in FILES}
        self.publish(V1, self.payload)

    def publish(self, ref, payload):
        src = self.box / ref
        src.mkdir()
        hashes = {name: sha(data) for name, data in payload.items()}
        blobs = {f"skills/homemanager-ai/{name}": data for name, data in payload.items()}
        blobs[MANIFEST] = json.dumps({"schema": 1, "files": hashes}).encode()
        index = self.box / "index"
        urls = json.loads(index.read_bytes()) if index.exists() else {}
        for name, data in blobs.items():
            path = src / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            urls[f"{REPO}{name}?ref={ref}"] = str(path.relative_to(self.box))
        index.write_text(json.dumps(urls))

    def cli(self, action="install", agent="codex", ref=V1, *, ok=True, extra_env=None):
        proc = subprocess.run(
            [sys.executable, "-IBS", str(SCRIPT), action, agent, "--ref", ref],
            env={**self.env, **(extra_env or {})},
            cwd=self.home,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        if ok:
            assert proc.returncode == 0, proc.stderr
        else:
            assert proc.returncode != 0, proc.stdout
            assert "Traceback" not in proc.stderr
        return proc

    def test_repeat_retries_runtime_setup_without_rewriting_the_skill(self):
        self.cli()
        namespace = runpy.run_path(str(SCRIPT))
        run = namespace["run"]
        original = self.home / ".agents/skills/homemanager-ai/SKILL.md"
        before = original.stat().st_mtime_ns
        from unittest.mock import Mock

        setup = Mock(return_value="browser ready")
        run.__globals__["browser_setup"] = setup
        with patch.dict(os.environ, self.env, clear=True):
            assert "unchanged:" in run("install", "codex", V1)
        setup.assert_called_once()
        assert original.stat().st_mtime_ns == before

    def test_pinned_install_only_writes_allowlisted_payload_and_receipt(self):
        self.cli()
        dest = self.home / ".agents/skills/homemanager-ai"
        actual = {str(p.relative_to(dest)) for p in dest.rglob("*") if p.is_file()}
        assert actual == {*FILES, ".homemanager-skill-receipt.json"}
        assert not any(p.is_symlink() for p in self.home.rglob("*"))
        assert {name: (dest / name).read_bytes() for name in FILES} == self.payload
        assert not (dest / "scripts/field_report.py").stat().st_mode & 0o111
        calls = [json.loads(line) for line in (self.box / "calls").read_text().splitlines()]
        requests = [next(arg for arg in call if arg.startswith(REPO)) for call in calls]
        assert requests[0] == f"{REPO}{MANIFEST}?ref={V1}"
        assert sorted(requests) == sorted(json.loads((self.box / "index").read_text()))

    def test_upgrade_the_extension_layout_without_deleting_foreign_content(self):
        dest = self.home / ".agents/skills/homemanager-ai"
        old = {name: b"extension: " + name.encode() for name in PREVIOUS}
        for name, data in old.items():
            path = dest / name
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            path.write_bytes(data)
        receipt = {
            "schema": 1,
            "repo_id": 1473915240,
            "ref": V1,
            "agent": "codex",
            "files": {name: sha(data) for name, data in old.items()},
        }
        (dest / ".homemanager-skill-receipt.json").write_text(json.dumps(receipt))
        self.publish(V2, self.payload)
        unrelated = dest / "browser/notes.txt"
        unrelated.write_text("retain")
        self.cli(ref=V2, ok=False)
        assert unrelated.read_text() == "retain" and not (dest / "scripts/hm_browser.py").exists()
        unrelated.unlink()
        self.cli(ref=V2)
        assert (dest / "scripts/hm_browser.py").is_file()
        assert not (dest / "browser").exists()

    def test_payload_transport_is_byte_exact_and_detects_corruption(self):
        cases = (
            ({"CORRUPT": "scripts/hm_browser.py"}, "digest mismatch"),
            ({"LIE_SIZE": "SKILL.md"}, "invalid response"),
        )
        for env, message in cases:
            with self.subTest(env=env):
                result = self.cli(ok=False, extra_env=env)
                assert message in result.stderr
                assert not (self.home / ".agents/skills/homemanager-ai").exists()
        self.cli()
        installed = (self.home / ".agents/skills/homemanager-ai/scripts/hm_browser.py").read_bytes()
        assert installed == self.payload["scripts/hm_browser.py"]

    def test_upgrade_the_original_five_file_receipt_without_retiring_foreign_content(self):
        dest = self.home / ".agents/skills/homemanager-ai"
        old = {name: self.payload[name] for name in ORIGINAL}
        for name, data in old.items():
            path = dest / name
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            path.write_bytes(data)
        receipt = {
            "schema": 1,
            "repo_id": 1473915240,
            "ref": V1,
            "agent": "codex",
            "files": {name: sha(data) for name, data in old.items()},
        }
        (dest / ".homemanager-skill-receipt.json").write_text(json.dumps(receipt))
        self.publish(V2, self.payload)
        unrelated = dest / "personal-note.txt"
        unrelated.write_text("retain")
        self.cli(ref=V2, ok=False)
        assert unrelated.read_text() == "retain" and not (dest / "browser").exists()
        unrelated.unlink()
        self.cli(ref=V2)
        assert (dest / "scripts/hm_browser.py").read_bytes() == self.payload["scripts/hm_browser.py"]
        assert (dest / "scripts/compare_reads.py").is_file()
        self.gh.unlink()
        self.cli("uninstall", ref=V2)
        assert not dest.exists()

    def test_update_noop_and_offline_uninstall(self):
        self.publish(V2, {**self.payload, "SKILL.md": b"second revision"})
        self.cli()
        dest = self.home / ".agents/skills/homemanager-ai"
        sibling = dest.parent / "another skill"
        sibling.mkdir()
        sentinel = sibling / "notes.txt"
        sentinel.write_text("keep me")

        def metadata():
            return [
                (p, p.stat().st_ino, p.stat().st_mtime_ns, p.stat().st_ctime_ns) for p in sorted(self.home.rglob("*"))
            ]

        before = metadata()
        self.cli()
        assert metadata() == before
        self.cli(ref=V2)
        assert (dest / "SKILL.md").read_bytes() == b"second revision"
        self.gh.unlink()
        self.cli("uninstall", ref=V1, ok=False)
        assert (dest / "SKILL.md").read_bytes() == b"second revision"
        self.cli("uninstall", ref=V2)
        self.cli("uninstall", ref=V2)
        assert list(dest.parent.iterdir()) == [sibling]
        assert sentinel.read_text() == "keep me"

    def test_default_and_profile_specific_agent_roots(self):
        for agent, var in (("claude", "CLAUDE_CONFIG_DIR"), ("hermes", "HERMES_HOME")):
            for override in (False, True):
                with self.subTest(agent=agent, override=override):
                    root = self.home / (f"custom {agent}" if override else f".{agent}")
                    if override:
                        self.env[var] = str(root)
                    self.cli(agent=agent)
                    dest = root / "skills/homemanager-ai"
                    assert (dest / "SKILL.md").read_bytes() == self.payload["SKILL.md"]
                    self.cli("uninstall", agent)
                    assert not dest.exists()

    def test_invalid_selector_or_ref_never_calls_gh(self):
        for ref in ("main", "", V1[:-1], V1 + "0", "x" * 40, V1 + "\n", "--hostname=elsewhere"):
            with self.subTest(ref=ref):
                self.cli(ref=ref, ok=False)
        self.cli(agent="../other", ok=False)
        assert not (self.box / "calls").exists()
        assert list(self.home.iterdir()) == []

    def test_invalid_manifest_never_requests_payload(self):
        path = self.box / V1 / MANIFEST
        original = path.read_text()
        hashes = json.loads(original)["files"]
        variants = [
            b"not JSON",
            original.replace('"schema": 1', '"schema": true').encode(),
            original.replace('"schema": 1', '"schema": 2, "schema": 1').encode(),
        ]
        for files in ({**hashes, "../engine": sha(b"")}, {"SKILL.md": hashes["SKILL.md"]}, {**hashes, "NOTICE.md": 1}):
            variants.append(json.dumps({"schema": 1, "files": files}).encode())
        for data in variants:
            with self.subTest(data=data[:70]):
                path.write_bytes(data)
                self.cli(ok=False)
                calls = self.box / "calls"
                assert len(calls.read_text().splitlines()) == 1
                calls.unlink()
                assert list(self.home.iterdir()) == []

    def test_last_download_failure_or_bad_hash_preserves_original(self):
        self.cli()
        self.publish(V2, {**self.payload, "SKILL.md": b"changed"})
        last = self.box / V2 / "skills/homemanager-ai/NOTICE.md"
        dest = self.home / ".agents/skills/homemanager-ai"
        before = {p: (p.read_bytes(), p.stat().st_ino) for p in dest.rglob("*") if p.is_file()}
        last.unlink()
        for failure in ("download", "digest"):
            with self.subTest(failure=failure):
                if failure == "digest":
                    last.write_bytes(b"unexpected content")
                self.cli(ref=V2, ok=False)
                assert list(dest.parent.iterdir()) == [dest]
                assert {p: (p.read_bytes(), p.stat().st_ino) for p in dest.rglob("*") if p.is_file()} == before

    def test_collision_symlink_or_untrusted_parent_is_never_followed(self):
        base = self.home / ".agents"
        outside = self.box / "outside"
        outside.mkdir()
        base.symlink_to(outside, target_is_directory=True)
        self.cli(ok=False)
        self.cli("uninstall", ok=False)
        assert not list(outside.iterdir())
        base.unlink()
        parent = base / "skills"
        parent.mkdir(parents=True)
        dest = parent / "homemanager-ai"
        dest.symlink_to(outside, target_is_directory=True)
        self.cli(ok=False)
        self.cli("uninstall", ok=False)
        assert dest.is_symlink() and not list(outside.iterdir())
        dest.unlink()
        dest.mkdir()
        self.cli(ok=False)
        self.cli("uninstall", ok=False)
        assert not list(dest.iterdir())
        dest.rmdir()
        base.chmod(0o777)
        self.cli(ok=False)
        assert not list(parent.iterdir())
        assert base.stat().st_mode & 0o777 == 0o777

    def test_drift_blocks_update_and_uninstall(self):
        self.cli()
        self.publish(V2, self.payload)
        dest = self.home / ".agents/skills/homemanager-ai"
        helper = dest / "scripts/field_report.py"
        receipt = dest / ".homemanager-skill-receipt.json"
        outside = self.box / "private notes"
        outside.write_bytes(helper.read_bytes())
        old_receipt = receipt.read_bytes()
        for drift in ("edited", "missing", "symlink", "hardlink", "extra", "foreign receipt", "read-only subdir"):
            with self.subTest(drift=drift):
                helper.unlink()
                if drift == "symlink":
                    helper.symlink_to(outside)
                elif drift == "hardlink":
                    os.link(outside, helper)
                elif drift != "missing":
                    helper.write_bytes(b"mine" if drift == "edited" else outside.read_bytes())
                if drift == "extra":
                    (dest / "my work").mkdir()
                elif drift == "foreign receipt":
                    receipt.write_bytes(old_receipt.replace(b'"codex"', b'"claude"'))
                elif drift == "read-only subdir":
                    helper.parent.chmod(0o500)
                before = {p: p.lstat() for p in dest.rglob("*")}
                self.cli(ref=V2, ok=False)
                self.cli("uninstall", ok=False)
                assert {p: (p.lstat().st_ino, p.lstat().st_ctime_ns) for p in dest.rglob("*")} == {
                    p: (s.st_ino, s.st_ctime_ns) for p, s in before.items()
                }
                if drift == "extra":
                    (dest / "my work").rmdir()
                if drift == "read-only subdir":
                    helper.parent.chmod(0o700)
                if not helper.exists():
                    helper.touch()
                receipt.write_bytes(old_receipt)
        assert outside.read_bytes() == self.payload["scripts/field_report.py"]

    def test_competing_writer_is_refused(self):
        self.cli()
        parent = self.home / ".agents/skills"
        fd = os.open(parent, os.O_RDONLY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            self.cli("uninstall", ok=False)
            assert (parent / "homemanager-ai/SKILL.md").exists()
        finally:
            os.close(fd)
        self.cli("uninstall")

    def test_leftover_transaction_is_preserved_for_inspection(self):
        self.cli()
        parent = self.home / ".agents/skills"
        work = parent / ".homemanager-ai.transaction"
        work.mkdir()
        backup = work / "previous"
        (parent / "homemanager-ai").rename(backup)
        for action in ("install", "uninstall"):
            self.cli(action, ok=False)
            assert (backup / "SKILL.md").read_bytes() == self.payload["SKILL.md"]
            assert list(parent.iterdir()) == [work]

    def test_relative_path_entry_cannot_select_gh_from_current_directory(self):
        self.gh.rename(self.home / "gh")
        self.env["PATH"] = "."
        self.cli(ok=False)
        assert not (self.box / "calls").exists()

    def test_darwin_directory_with_write_acl_is_refused(self):
        ns = runpy.run_path(str(SCRIPT))
        mode = stat.filemode(self.home.stat().st_mode).encode()
        listing = subprocess.CompletedProcess(
            [], 0, mode + b"@ 1 user staff 64 123 .\n 0: group:staff allow add_file\n", b""
        )
        failure = self.assertRaisesRegex(ValueError, "ACL")  # noqa: PT027 -- stdlib test suite
        with (
            patch.object(sys, "platform", "darwin"),
            patch.object(os, "access", return_value=True),
            patch.object(subprocess, "run", return_value=listing),
            failure,
        ):
            ns["trusted_dir"](self.home, True)

    def test_promotion_failure_restores_previous_tree(self):
        self.cli()
        self.publish(V2, {**self.payload, "SKILL.md": b"new"})
        dest = self.home / ".agents/skills/homemanager-ai"
        rename = Path.rename

        def fail_stage(path, target):
            if path.name == "new" and target == dest:
                raise OSError("synthetic publish failure")
            return rename(path, target)

        run = runpy.run_path(str(SCRIPT))["run"]
        failure = self.assertRaisesRegex(OSError, "synthetic publish failure")  # noqa: PT027 -- stdlib test suite
        with patch.dict(os.environ, self.env, clear=True), patch.object(Path, "rename", fail_stage), failure:
            run("install", "codex", V2)
        assert {name: (dest / name).read_bytes() for name in FILES} == self.payload
        assert list(dest.parent.iterdir()) == [dest]
        self.cli("uninstall")


if __name__ == "__main__":
    unittest.main()
