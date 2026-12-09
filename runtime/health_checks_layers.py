"""Health checks for the layer doors, pre-approvals, approvals, the scan lab and the agents.
Same contract as health_checks.py: each returns a check dict and changes nothing."""

import hashlib
import json
import os
import subprocess
from pathlib import Path

from .health_checks import DEGRADED, DOCKER_TIMEOUT_SECONDS, HEALTHY, NOT_CONNECTED, UNKNOWN, check

RUNNING = "true"


def lab_check(name, container):
    """Is this scan target's container running? Checked with `docker inspect`, nothing else."""
    try:
        done = subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", container], shell=False,
                              capture_output=True, text=True, timeout=DOCKER_TIMEOUT_SECONDS)
    except (OSError, subprocess.SubprocessError):
        return check(name, UNKNOWN, "Docker did not answer")
    running = done.returncode == 0 and done.stdout.strip() == RUNNING
    return check(name, HEALTHY if running else DEGRADED, "container running" if running else "container stopped")


def manifest_check(layer, manifest_path, root):
    """Accepted versions of this layer's files against the files as they are now."""
    try:
        entries = json.loads(Path(manifest_path).read_text(encoding="utf-8"))["layers"].get(layer, [])
        stale = [e["path"] for e in entries
                 if hashlib.sha256((Path(root) / e["path"]).read_bytes()).hexdigest() != e["sha256"]]
    except (OSError, ValueError, KeyError, TypeError):
        return check("Accepted versions", DEGRADED, "manifest unreadable")
    if not entries:
        return check("Accepted versions", NOT_CONNECTED, "no files accepted yet")
    return check("Accepted versions", DEGRADED if stale else HEALTHY,
                 f"{len(stale)} of {len(entries)} changed since accepted" if stale else f"{len(entries)} accepted, unchanged")


def door_reads_check(layer, log_path):
    """Has the layer door seen a read for this layer? No read means nothing is wired to it yet."""
    try:
        lines = Path(log_path).read_text(encoding="utf-8").splitlines()
    except OSError:
        lines = []
    reads = sum(1 for line in lines if f'"layer":"{layer}"' in line)
    return check("Door reads", HEALTHY if reads else NOT_CONNECTED, f"{reads} read(s) recorded" if reads else "no read recorded yet")


def preapproval_check(path):
    if not Path(path).is_file():
        return check("Pre-approvals", NOT_CONNECTED, "not set up (no file)")
    try:
        count = len(json.loads(Path(path).read_text(encoding="utf-8"))["preapprovals"])
    except (OSError, ValueError, KeyError, TypeError):
        return check("Pre-approvals", DEGRADED, "file unreadable")
    return check("Pre-approvals", HEALTHY, f"{count} entr{'y' if count == 1 else 'ies'}")


def pending_check(store):
    pending = len(store.approvals("pending"))
    return check("Approvals", HEALTHY, f"{pending} waiting for a person")


def agent_checks(planners, which):
    found = {"demo": True, "copilot": which("copilot") is not None, "local": bool(os.environ.get("CSBC_LLM_URL")),
             "claude": which("claude") is not None}
    return [check(name, HEALTHY if found.get(name) else NOT_CONNECTED,
                  "available" if found.get(name) else "command not found") for name in planners]

