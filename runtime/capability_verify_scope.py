"""The scope a human approves for a Garage verification (what is approved is what runs)."""

import hashlib
import json
import subprocess
from tools.verification import candidate as verification_candidate
from tools.verification.contracts import ContractError
from .contracts import RuntimeFault
from .capability_base import LAB_HOST, LAB_PORT, VERIFY_TOOL, _DIGEST, _LAB_NAME, _lab_container, _minimal_env


def _lab_revision(lab_container):
    """The lab image digest (64 hex), read from Docker, pinned into the approved scope."""
    unavailable = RuntimeFault("The lab image digest is unavailable.", "verify_unavailable")
    if not isinstance(lab_container, str) or not _LAB_NAME.fullmatch(lab_container):
        raise unavailable
    try:
        done = subprocess.run(["docker", "inspect", lab_container, "--format", "{{.Image}}"],
                              shell=False, capture_output=True, text=True, timeout=10,
                              env=_minimal_env())
    except (OSError, subprocess.SubprocessError):
        raise unavailable
    digest = done.stdout.strip()
    if digest.startswith("sha256:"):
        digest = digest[len("sha256:"):]
    if done.returncode != 0 or not _DIGEST.fullmatch(digest):
        raise unavailable
    return digest


def _verify_subject(task):
    """The repository + issue Garage records are built for; off or incomplete means no verification."""
    subject = task.get("verify_subject")
    if not isinstance(subject, dict):
        raise RuntimeFault("The verification subject is off or incomplete. Set CSBC_REPOSITORY and "
                           "CSBC_ISSUE, then turn the subject switch on in the 99 DEV tab.",
                           "verify_unavailable")
    return subject


def _verify_scope(task, payload):
    recipe = payload.get("recipe") if isinstance(payload, dict) else None
    tags = payload.get("tags") if isinstance(payload, dict) else None
    refused = RuntimeFault("The proposed verification recipe was refused by the verifier contract.",
                           "invalid_agent_decision")
    if not isinstance(recipe, dict) or not isinstance(tags, dict):
        raise refused
    lab = _lab_container(task)
    origin = f"http://{LAB_HOST}:{LAB_PORT}"
    revision = _lab_revision(lab)
    subject = _verify_subject(task)
    try:
        records = verification_candidate.build_records(
            origin, recipe, "scope-check", finding_label=f"ISSUE-{subject['issue']}",
            revision=revision, repository=subject["repository"], issue=subject["issue"])
        canonical = json.dumps(recipe, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    except (ContractError, TypeError, ValueError):
        raise refused
    routes = sorted(set(records["approval"]["scope"]["routes"]))
    digest = hashlib.sha256(canonical.encode("ascii")).hexdigest()[:8]
    return {
        "schema_version": 1, "run_id": f"csbc-{VERIFY_TOOL}-{task['id']}-{digest}", "tool": VERIFY_TOOL,
        "target": {"url": origin}, "route": ", ".join(routes), "method": "GET",
        "data_class": "synthetic", "identity_ref": "lab-anonymous",
        "limits": {"max_requests": 2, "max_seconds": 30}, "network_class": "private",
        "lab_container": lab, "recipe": recipe, "tags": tags, "revision": revision,
        "subject": {"repository": subject["repository"], "issue": subject["issue"]},
    }
