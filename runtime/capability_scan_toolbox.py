"""Running the toolbox for one approved scan (bundle dirs, Rust gate, real call)."""

import io
import json
import logging
import os
import shutil
import tempfile
import time
from pathlib import Path
from tools.toolbox import cli as toolbox_cli
from . import oc_app, parser_live, tool_run_record, zap_access, zap_lock
from .contracts import RuntimeFault
from .capability_scan_scope import _write_private_approval

LOG = logging.getLogger("csbc.runtime")
MAX_LOGGED_STDERR = 2000  # the toolbox's own refusal text; no request or model payload is in it


# Test seam only: production calls go through tools.toolbox.cli.main with its
# own defaults (real Docker, the shipped catalog, the real decisions and
# ledger). Tests monkeypatch this dict, typically with a fake runner and a
# scratch ledger path; nothing here ever calls Docker directly.
TOOLBOX_OVERRIDES = {}


GATE_SHADOW_ENV = "CSBC_GATE_SHADOW"  # "1" = rollback: the Rust gate only observes, Python decides


def _run_base_dir(task):
    return Path(tempfile.gettempdir()) / "csbc-toolbox-runs" / task["run_id"]


USABLE_SCAN = ("candidate_signals", "no_signals")  # the scan completed and its parser produced output


def _keep_full_evidence(task, tool_id, bundle_dir, normalized):
    """The bundle dir is deleted after the run; the full normalized record (every signal) is kept
    so signals dropped by scan_compact stay recoverable. None when it cannot be written."""
    try:
        keep = _run_base_dir(task) / "evidence"
        keep.mkdir(mode=0o700, parents=True, exist_ok=True)
        path = keep / f"{bundle_dir.name}.json"
        path.write_text(json.dumps(normalized, ensure_ascii=True, sort_keys=True), encoding="utf-8")
        return str(path)
    except OSError:
        return None


def _bundle_dir(task, tool_id):
    base = _run_base_dir(task)
    base.mkdir(mode=0o700, parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix=f"{tool_id}-", dir=base))


def _set_values(extra_args):
    """The --set NAME=VALUE pairs the toolbox will use, parsed by the toolbox's own parser."""
    items = [extra_args[i + 1] for i, arg in enumerate(extra_args[:-1]) if arg == "--set"]
    return toolbox_cli._parse_sets(items)


def _rust_gate(tool_id, approval, extra_args):
    """The Rust gate judges the exact approval document and values before the toolbox runs. By
    default it ENFORCES and fails closed: a deny, a missing or broken binary, bad output or a
    timeout all stop the scan. The toolbox's own Python gate still runs after it, so both must
    allow. CSBC_GATE_SHADOW=1 is the rollback switch: observation only, Python alone decides.
    The one subprocess is inside tools/toolbox/rust_gate.py, the single approved wrapper."""
    shadow = os.environ.get(GATE_SHADOW_ENV) == "1"
    try:
        from tools.toolbox import rust_gate
        check = rust_gate.shadow_check if shadow else rust_gate.rust_check
        verdict = check(tool_id, approval, run_id=approval.get("run_id"), values=_set_values(extra_args))
    except Exception:  # shadow: observation only; enforcing: any fault below is a refusal
        verdict = {"verdict": "deny", "kind": "RustGateError"}
    if not shadow and verdict.get("verdict") != "allow":
        raise RuntimeFault(f"The Rust gate refused this scan ({verdict.get('kind')}).", "scan_refused")
    return {"verdict": verdict.get("verdict"), "kind": verdict.get("kind"), "reason": verdict.get("reason"),
            "mode": "shadow" if shadow else "enforce"}


def _run_toolbox(tool_id, task, lab_container, approval, extra_args=()):
    """Call the toolbox library directly. Return the normalized evidence dict. The toolbox itself
    never spawns this module's subprocesses; the Rust gate wrapper is the only exception."""
    gate = tool_run_record.gate_facts(_rust_gate(tool_id, approval, extra_args))
    started = time.monotonic()
    bundle_dir = _bundle_dir(task, tool_id)
    approval_path = _write_private_approval(json.dumps(approval))
    try:
        where = [] if "lab_container" not in approval and "oc_tunnel" not in approval else [
            "--oc-tunnel" if oc_app.for_task(task) else "--lab-container", lab_container]  # source tools attach to no app
        argv = ["run", tool_id, "--approval", approval_path, "--out", str(bundle_dir)] + where + list(extra_args)
        out, err = io.StringIO(), io.StringIO()
        with zap_lock.one_zap(tool_id), zap_access.zap_login(tool_id, task):  # one ZAP at a time; optional login header
            code = toolbox_cli.main(argv, stdout=out, stderr=err, **TOOLBOX_OVERRIDES)
        if code != 0:
            LOG.warning("Toolbox refused %s (exit %s): %s", tool_id, code, err.getvalue()[:MAX_LOGGED_STDERR])
            raise RuntimeFault("The toolbox refused this scan: " + " ".join(err.getvalue().split())[:200], "scan_refused")
        normalized_path = bundle_dir / "evidence" / f"{tool_id}-normalized.json"
        with open(normalized_path, "r", encoding="utf-8") as handle:
            normalized = json.load(handle)
        if normalized.get("reason_code") in USABLE_SCAN:  # exit 0 only means the bundle was written
            parser_live.record_first_live(tool_id)
        normalized["evidence_file"] = _keep_full_evidence(task, tool_id, bundle_dir, normalized)
        normalized["toolrun"] = {"tool": tool_id, "gate": gate, **tool_run_record.container_facts(bundle_dir, tool_id, time.monotonic() - started)}
        exit_code = normalized["toolrun"].get("exit")
        normalized["pygate"] = {"tool": tool_id, "verdict": "allow", "reason": f"python gate allowed; tool exit {exit_code}", "scope": {k: (approval.get("scope") or {}).get(k) for k in ("target", "route", "mode")}}  # toolbox exit 0 = Python gate allowed
        return normalized
    finally:
        os.unlink(approval_path)
        shutil.rmtree(bundle_dir, ignore_errors=True)
        try:
            os.rmdir(_run_base_dir(task))  # only removes it once empty; harmless if not
        except OSError:
            pass
