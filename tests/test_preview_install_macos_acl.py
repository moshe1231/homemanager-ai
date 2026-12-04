"""Portable Darwin ACL policy tests; model the Darwin-only metadata responses."""

import os
import runpy
import stat
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/install_preview.py"
DENY = b" 0: group:everyone deny delete\n"


@pytest.fixture
def inspect_acl(tmp_path, monkeypatch):
    ns = runpy.run_path(str(SCRIPT))["trusted_directory"].__globals__
    monkeypatch.setitem(ns, "sys", SimpleNamespace(platform="darwin"))
    info = tmp_path.stat()
    mode = stat.filemode(info.st_mode).encode()

    def inspect(marker, aces, *, boundary=None, stderr=b"", status=0, header=None, readable=True):
        line = mode + marker + b" 2 runner staff 64 1700000000 .\n" if header is None else header

        def security_access(p, mode):
            assert p == tmp_path and mode == 1 << 19  # Darwin _RPERM_OK, not POSIX R_OK
            return readable

        def ls(argv, *, check, **kwargs):
            result = subprocess.CompletedProcess(argv, status, line + aces, stderr)
            if check:
                result.check_returncode()
            return result

        monkeypatch.setattr(subprocess, "run", ls)
        monkeypatch.setitem(ns, "os", SimpleNamespace(getuid=os.getuid, access=security_access))
        ns["trusted_directory"](tmp_path, info, boundary or tmp_path)

    return inspect, ns["Refused"]


def test_darwin_accepts_single_explicit_deny_on_parent(inspect_acl):
    inspect, _ = inspect_acl
    inspect(b"+", DENY)


@pytest.mark.parametrize(("marker", "aces"), [(b" ", b""), (b"@", b""), (b"@", DENY)])
def test_darwin_baseline_and_xattr_marker(inspect_acl, marker, aces):
    # On Darwin '@' (xattrs) takes precedence over '+' even when ls -e prints an ACL.
    inspect, _ = inspect_acl
    inspect(marker, aces)


@pytest.mark.parametrize(
    ("marker", "aces"),
    [
        (b"+", b""),
        (b" ", DENY),
        (b"?", DENY),
        (b"@", b" 0: group:everyone allow delete_child\n"),
        (b"+", DENY + b" 1: group:everyone allow add_file\n"),
        (b"+", DENY + DENY.replace(b"0:", b"1:")),
        (b"+", DENY.replace(b"group:everyone", b"user:everyone")),
        (b"+", DENY.replace(b"group:everyone", b"group:staff")),
        (b"+", DENY.replace(b"deny", b"inherited deny")),
        (b"+", DENY.replace(b"delete", b"delete,file_inherit,directory_inherit")),
        (b"+", DENY.replace(b"delete", b"delete_child")),
        (b"+", DENY.replace(b"delete", b"delete,writeattr")),
        (b"+", DENY.replace(b"0:", b"1:")),
        (b"+", DENY.rstrip(b"\n")),
        (b"+", DENY + b"\n"),
    ],
)
def test_darwin_refuses_other_acls(inspect_acl, marker, aces):
    inspect, refused = inspect_acl
    with pytest.raises(refused, match="ACL"):
        inspect(marker, aces)


@pytest.mark.parametrize("header", [b"", b"\n", b"unrecognized\n", b"drwx------ 2 runner staff"])
def test_darwin_refuses_missing_or_malformed_metadata(inspect_acl, header):
    inspect, refused = inspect_acl
    with pytest.raises(refused, match="ACL"):
        inspect(b"", b"", header=header)


@pytest.mark.parametrize(("status", "stderr"), [(1, b""), (0, b"metadata unavailable\n")])
def test_darwin_refuses_failed_or_partial_listing(inspect_acl, status, stderr):
    inspect, refused = inspect_acl
    with pytest.raises(refused, match="ACL"):
        inspect(b"+", DENY, status=status, stderr=stderr)


def test_darwin_refuses_deny_inside_managed_tree(inspect_acl, tmp_path):
    inspect, refused = inspect_acl
    with pytest.raises(refused, match="ACL"):
        inspect(b"+", DENY, boundary=tmp_path.parent)


def test_darwin_refuses_unreadable_acl_even_if_ls_reports_no_entries(inspect_acl):
    inspect, refused = inspect_acl
    with pytest.raises(refused, match="ACL"):
        inspect(b" ", b"", readable=False)
