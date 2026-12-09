"""Running one approved Garage 2.0 verification: the Rust binary inside the existing verifier image,
behind the recording proxy. The binary is mounted read-only; no new image is built.

The verdict comes only from the binary (a pure decision table). The proxy is an independent witness:
if its request count disagrees with the binary's, the result is downgraded to undetermined."""

import json
import os
import shutil
import subprocess
import tempfile
import time

from .capability_base import (LAB_HOST, LAB_PORT, VERIFIER_IMAGE, VERIFY_NETWORK, VERIFY_TOOL,
                              _RESULT_STATUSES, _host_key_for, _lab_container, _minimal_env, _write_private_json)
from .capability_verify_proxy import _read_result, _read_traffic, _start_proxy, _stop_proxy
from .capability_verify_scope import _verify_subject
from . import garage2_oc, lab_reset, zap_access
from .contracts import RuntimeFault
from .garage2_checks import _meta, confidence, count_records, lab_unchanged
from .garage2_scope import BINARY
from .method_catalog import safe_methods


def _command(tmp, gateway, scope, methods):
    routes = ",".join(path.strip() for path in scope["route"].split(",") if path.strip())
    return [
        "docker", "run", "--rm", "--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
        "--pids-limit", "64", "--memory", "128m", "--tmpfs", "/tmp:rw,noexec,nosuid,size=16m",
        "--network", VERIFY_NETWORK, "--user", f"{os.getuid()}:{os.getgid()}", "--env", zap_access.GARAGE_AUTH_ENV,
        "--mount", f"type=bind,src={tmp}/in,dst=/input,readonly", "--mount", f"type=bind,src={tmp}/out,dst=/output",
        "--mount", f"type=bind,src={BINARY},dst=/garage2,readonly", "--entrypoint", "/garage2", VERIFIER_IMAGE,
        "verify", "--target-host", gateway, "--target-port", str(LAB_PORT), "--pinned-host", LAB_HOST,
        "--routes", routes, "--methods", methods,
        "--max-requests", str(scope["limits"]["max_requests"]), "--max-seconds", str(scope["limits"]["max_seconds"]),
        "--recipe", "/input/recipe.json", "--meta", "/input/meta.json", "--out", "/output"]


def _verify_execute_v2(task):
    approval = task.get("approval")
    if not isinstance(approval, dict) or not approval.get("decided_by") or not isinstance(approval.get("scope"), dict):
        raise RuntimeFault("A human approval is required before this verification.", "approval_required")
    scope, proxy, result, traffic, seen, started = approval["scope"], None, None, [], None, time.monotonic()
    code = None
    oc = bool(scope.get("oc_tunnel"))
    tmp = tempfile.mkdtemp(prefix="csbc-garage2-")
    try:
        os.mkdir(os.path.join(tmp, "in"), 0o700)
        os.mkdir(os.path.join(tmp, "out"), 0o700)
        _verify_subject(task)  # the subject switch must still be on
        lab_unchanged(task, scope)
        lab_reset.before_run(scope, task.get("others_running", 0))
        if not BINARY.is_file():
            raise RuntimeFault("Garage 2.0 is not built (crates/garage2-rs).", "verify_unavailable")
        _write_private_json(os.path.join(tmp, "in", "recipe.json"), scope["recipe"])
        _write_private_json(os.path.join(tmp, "in", "meta.json"), _meta(scope, approval))
        methods, limits = ",".join(scope.get("methods") or safe_methods()), scope["limits"]
        if oc:
            garage2_oc.check_network()
            argv = garage2_oc.command(tmp, scope, methods, BINARY)
        else:
            proxy, gateway = _start_proxy(tmp, _lab_container(task), limits["max_seconds"],
                                          ("--max-requests", str(limits["max_requests"]), "--require-max-requests",
                                           "--allow-methods", methods))
            argv = _command(tmp, gateway, scope, methods)
        try:
            env = zap_access.garage_env(task, _minimal_env())  # app login token, by env name only; never logged
            code = subprocess.run(argv, shell=False, capture_output=True, timeout=90, env=env).returncode
            result = _read_result(os.path.join(tmp, "out"))
        except (OSError, subprocess.SubprocessError):
            result = None
        if not oc:  # the tunnel port is the owner's: no proxy witness, the binary's own budget applies
            _stop_proxy(proxy)
            traffic = _read_traffic(tmp)
            seen = count_records(tmp)
    finally:
        if proxy is not None:
            _stop_proxy(proxy)
        shutil.rmtree(tmp, ignore_errors=True)
    result = result or {}
    status, reason, used = result.get("status"), result.get("reason"), result.get("requests_used")
    if status not in _RESULT_STATUSES:
        status, reason = "blocked", "no_result"
    elif not oc and status in ("confirmed", "not_reproduced") and (
            type(used) is not int or seen is None or used != seen or seen > scope["limits"]["max_requests"]):
        status, reason = "undetermined", "traffic_mismatch"  # the proxy saw a different number of requests
    tags = scope.get("tags") or {}
    garage = {key: result.get(key) for key in ("run_id", "checks", "hypothesis", "control", "refutations",
                                               "stability", "requests_used", "budget")}
    grade = confidence(status, traffic)
    garage.update(status=status, confidence=grade, reason=reason, recipe_ref=scope["recipe"].get("recipe_ref"),
                  claim=(scope["recipe"].get("hypothesis") or {}).get("claim"))
    run = {"tool": VERIFY_TOOL, "exit": code, "seconds": round(time.monotonic() - started, 1), "recipe": scope["recipe"].get("recipe_ref"),
           "gate": {"verdict": status, "mode": "garage2", "reason": reason}}
    return {"phase": "verification", "verdict": status, "confidence": grade,
            "summary": f"Garage 2.0 {status} ({reason}) for {tags.get('vulnclass')}/{tags.get('severity')}",
            "assets": [{"key": _host_key_for(VERIFY_TOOL, task), "kind": "host", "label": "Verified OC host" if oc else "Verified lab host"}],
            "evidence": json.dumps({"tags": tags, "garage": garage, "toolrun": run, "traffic": traffic,
                                    "limitations": result.get("limitations")}, sort_keys=True)}
