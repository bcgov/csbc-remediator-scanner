"""Append-only local ledger of consumed approvals (single use).

Each real run records one line: the run id, the SHA-256 of the approval file
and the time. A run id or an approval hash that is already in the ledger is
refused, so an approval file cannot be replayed for a second run.

This is a local control. It stops accidental and agent replay on this host.
It does not stop a user who can edit the ledger file. A signature or a
separate-owner approval file is the stronger option for phase 3.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import stat

from .errors import RUN_ID, ScopeError

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LEDGER = ROOT / "ops" / "workspace" / "toolbox-approval-ledger.jsonl"
MAX_LEDGER_BYTES = 4_194_304
_SHA = re.compile(r"^[0-9a-f]{64}$")


def _entries(data):
    runs, hashes = set(), set()
    for line in data.decode("utf-8", "replace").splitlines():
        if not line.strip():
            continue
        try:
            item = json.loads(line)
            runs.add(item["run_id"])
            hashes.add(item["approval_sha256"])
        except (ValueError, KeyError, TypeError):
            raise ScopeError("approval ledger: a line is invalid; refused") from None
    return runs, hashes


def _read_entries(path):
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags)
    except FileNotFoundError:
        return set(), set()
    except OSError:
        raise ScopeError("approval ledger: cannot be opened") from None
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_LEDGER_BYTES:
            raise ScopeError("approval ledger: not a usable regular file")
        with os.fdopen(fd, "rb", closefd=False) as handle:
            return _entries(handle.read(MAX_LEDGER_BYTES + 1))
    except OSError:
        raise ScopeError("approval ledger: cannot be read") from None
    finally:
        os.close(fd)


def check_unused(run_id, approval_sha256, ledger_path=DEFAULT_LEDGER):
    """Read-only replay check. Raise ScopeError if the approval is already consumed.

    It writes nothing. The caller consumes the entry with `consume` only after
    the run result is written, so a result that cannot be written does not burn
    the approval. The container and network names hold the run id, so a second
    run of the same approval at the same time fails at network create.
    """
    if not isinstance(run_id, str) or not RUN_ID.fullmatch(run_id) \
            or not isinstance(approval_sha256, str) or not _SHA.fullmatch(approval_sha256):
        raise ScopeError("approval ledger: invalid entry")
    runs, hashes = _read_entries(Path(ledger_path))
    if run_id in runs or approval_sha256 in hashes:
        raise ScopeError("approval: already used for a run; an approval is single use")


def consume(run_id, approval_sha256, when, ledger_path=DEFAULT_LEDGER):
    """Record (run_id, approval_sha256). Raise ScopeError on replay or any fault."""
    if not isinstance(run_id, str) or not RUN_ID.fullmatch(run_id) \
            or not isinstance(approval_sha256, str) or not _SHA.fullmatch(approval_sha256):
        raise ScopeError("approval ledger: invalid entry")
    path = Path(ledger_path)
    flags = os.O_RDWR | os.O_APPEND | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(path, flags, 0o600)
    except OSError:
        raise ScopeError("approval ledger: cannot be opened") from None
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_LEDGER_BYTES:
            raise ScopeError("approval ledger: not a usable regular file")
        if hasattr(os, "getuid") and info.st_uid != os.getuid():
            raise ScopeError("approval ledger: not owned by the current user")
        try:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_EX)
        except ImportError:  # pragma: no cover - not on POSIX
            pass
        os.lseek(fd, 0, os.SEEK_SET)
        chunks = []
        while True:
            chunk = os.read(fd, 65_536)
            if not chunk:
                break
            chunks.append(chunk)
        runs, hashes = _entries(b"".join(chunks))
        if run_id in runs or approval_sha256 in hashes:
            raise ScopeError("approval: already used for a run; an approval is single use")
        line = json.dumps({"run_id": run_id, "approval_sha256": approval_sha256,
                           "consumed_at": when.strftime("%Y-%m-%dT%H:%M:%SZ")},
                          sort_keys=True) + "\n"
        os.write(fd, line.encode("ascii"))
        os.fsync(fd)
    except OSError:
        raise ScopeError("approval ledger: cannot be written") from None
    finally:
        os.close(fd)
