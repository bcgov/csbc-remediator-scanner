"""Running one approved Garage verification in its container behind the proxy."""

import json
import os
import shutil
import subprocess
import tempfile
from tools.verification import candidate as verification_candidate
from tools.verification.contracts import ContractError
from .contracts import RuntimeFault
from .capability_base import LAB_HOST, VERIFIER_IMAGE, VERIFY_NETWORK, VERIFY_TOOL, _RESULT_STATUSES, _host_key_for, _lab_container, _minimal_env, _write_private_json
from .capability_verify_proxy import _read_result, _read_traffic, _start_proxy, _stop_proxy
from .capability_verify_scope import _verify_subject
from .garage2_checks import confidence


def _verify_execute(task):
    approval = task.get("approval")
    if not isinstance(approval, dict) or not approval.get("decided_by") or not isinstance(approval.get("scope"), dict):
        raise RuntimeFault("A human approval is required before this verification.", "approval_required")
    scope = approval["scope"]
    tmp = tempfile.mkdtemp(prefix="csbc-garage-")  # created 0700
    result = None
    traffic = []
    proxy = None
    try:
        os.mkdir(os.path.join(tmp, "in"), 0o700)
        os.mkdir(os.path.join(tmp, "out"), 0o700)
        try:
            _verify_subject(task)  # the switch must still be on; the approved subject is what runs
            finding_label = f"{approval['decided_by']}-{int(approval['decided_at'])}"
            records = verification_candidate.build_records(
                scope["target"]["url"], scope["recipe"], approval["decided_by"],
                finding_label=finding_label, revision=scope["revision"],
                repository=scope["subject"]["repository"], issue=scope["subject"]["issue"])
        except (ContractError, KeyError, TypeError):
            raise RuntimeFault("The approved verification scope is no longer valid.", "invalid_agent_decision")
        for name in ("request", "approval", "target", "recipe"):
            _write_private_json(os.path.join(tmp, "in", f"{name}.json"), records[name])
        proxy, gateway = _start_proxy(tmp, _lab_container(task), scope["limits"]["max_seconds"])
        command = [
            "docker", "run", "--rm", "--read-only", "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges", "--pids-limit", "64", "--memory", "128m",
            "--tmpfs", "/tmp:rw,noexec,nosuid,size=16m", "--network", VERIFY_NETWORK,
            "--add-host", f"{LAB_HOST}:{gateway}",
            "--user", f"{os.getuid()}:{os.getgid()}",
            "--mount", f"type=bind,src={tmp}/in,dst=/input,readonly",
            "--mount", f"type=bind,src={tmp}/out,dst=/output",
            VERIFIER_IMAGE, "verify", "--request", "/input/request.json",
            "--approval", "/input/approval.json", "--target", "/input/target.json",
            "--recipe", "/input/recipe.json", "--output-dir", "/output"]
        try:
            subprocess.run(command, shell=False, capture_output=True, timeout=90, env=_minimal_env())
            result = _read_result(os.path.join(tmp, "out"))
        except (OSError, subprocess.SubprocessError):
            result = None
        _stop_proxy(proxy)
        traffic = _read_traffic(tmp)
    finally:
        if proxy is not None:
            _stop_proxy(proxy)
        shutil.rmtree(tmp, ignore_errors=True)
    result = result or {}
    status = result.get("status")
    if status not in _RESULT_STATUSES:
        status = "blocked"
    tags = scope.get("tags") or {}
    recipe_ref = scope["recipe"].get("recipe_ref") if isinstance(scope.get("recipe"), dict) else None
    return {
        "phase": "verification",
        "summary": f"Garage verification {status} for {tags.get('vulnclass')}/{tags.get('severity')}",
        "verdict": status,
        "confidence": confidence(status, traffic),
        "assets": [{"key": _host_key_for(VERIFY_TOOL, task), "kind": "host", "label": "Verified lab host"}],
        "evidence": json.dumps({
            "tags": tags,
            "garage": {"status": status, "confidence": confidence(status, traffic), "recipe_ref": recipe_ref, "run_id": result.get("run_id"),
                       "checks": result.get("checks")},
            "traffic": traffic,
            "limitations": result.get("limitations")}, sort_keys=True),
    }
