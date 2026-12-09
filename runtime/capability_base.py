"""Shared constants, the Capability record and small helpers for every capability."""

import json
import os
import re
from dataclasses import dataclass
from tools.toolbox import evidence as toolbox_evidence
from typing import Callable
from . import fixtures
from . import oc_app
from .contracts import RuntimeFault


LAB_HOST = "lab.test"  # the one synthetic-lab host every scan approves


LAB_PORT = 8080  # the one synthetic-lab port every scan approves


FIXTURE_TOOLS = ("observe_fixture", "evaluate_fixture")


SCAN_TOOLS = ("scan_nmap", "scan_zap", "scan_tool")


TOOL_IDS = FIXTURE_TOOLS + SCAN_TOOLS  # every registered capability id, defined once


@dataclass(frozen=True)
class Capability:
    asset_keys: Callable  # (task) -> tuple of strings
    execute: Callable  # (task) -> result dict


def _fixture_capability(tool_id):
    """Wrap fixtures.py unchanged: same tool id, same asset keys, same result."""
    return Capability(
        asset_keys=lambda task: fixtures.asset_keys(tool_id),
        execute=lambda task: fixtures.execute(tool_id, task["fixture"]))


def _run_id_for(tool_id, task, mode=None):
    """A toolbox run id, unique per (capability, scan mode, task): the approval ledger is single-use per run id."""
    short = str(mode).removeprefix("zap_") if mode else None  # keeps the id within the 63-char run id limit
    return f"csbc-{tool_id}-{short}-{task['id']}" if short else f"csbc-{tool_id}-{task['id']}"


def _host_key_for(tool_id, task):
    """The graph key anchoring the scanned lab host. Computed, not read back from tool output,
    so it is known before the tool runs and still matches after it does. Stable across runs and
    tools: derived from the lab host and container only, so one target is one asset."""
    return toolbox_evidence.target_token("csbc-lab-target", f"{LAB_HOST}|{_scan_container(task)}")


def _scan_container(task):
    """The lab container a scan targets; for an oc_tunnel app, its app id (there is no container)."""
    app = oc_app.for_task(task)
    return app["id"] if app else _lab_container(task)


def _lab_container(task):
    target = task.get("target")
    if not isinstance(target, dict) or not target.get("lab_container"):
        raise RuntimeFault("This capability needs task['target']['lab_container'].", "invalid_request")
    return target["lab_container"]


# Capabilities that run a real tool. The Engine refuses to dispatch one until a human has approved
# its exact scope in the web UI (runtime/store.py approvals); the planner can never approve.
VERIFY_TOOL = "verify_candidate"  # needs approval like a scan, but is not a scan or a planner tool id


VERIFIER_IMAGE = "csbc-verifier:local"


VERIFY_NETWORK = "csbc-verify-net"


REMEDIATION_TOOL = "remediation_pr"  # FIX stage: gated, engine-proposed after PROVE, never a planner tool


APPROVAL_TOOLS = frozenset(SCAN_TOOLS) | {VERIFY_TOOL, REMEDIATION_TOOL}


_LAB_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")


_DIGEST = re.compile(r"[0-9a-f]{64}")


_RESULT_STATUSES = ("confirmed", "not_reproduced", "undetermined", "blocked")


APPROVAL_VALID_MINUTES = 20  # how long the toolbox document stays valid once the scan is claimed


def _minimal_env():
    return {"PATH": os.environ.get("PATH", ""), "HOME": os.environ.get("HOME", "")}


def _write_private_json(path, value):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        json.dump(value, handle, sort_keys=True)
