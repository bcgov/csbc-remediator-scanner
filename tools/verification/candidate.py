"""Assemble the four verification records for a trusted coordinator.

This never calls execute(); the human approval gate stays separate from the run.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import re
import uuid

from .contracts import (
    APPROVAL_SCHEMA, REQUEST_SCHEMA, _FINDING, _ID, ContractError, record_digest,
    validate_approval, validate_request,
)
from .executor import TARGET_SCHEMA, _recipe, _target

_REVISION64 = re.compile(r"^[0-9a-f]{64}$")


def _paths(recipe) -> list[str]:
    try:
        return sorted({recipe["control"]["path"], recipe["probe"]["path"]})
    except (KeyError, TypeError) as exc:
        raise ContractError("recipe: missing control or probe path") from exc


def build_records(origin, recipe, approver, *, finding_label, revision,
                  repository, issue, expires_in=600, now=None) -> dict:
    if not isinstance(recipe, dict) or not isinstance(approver, str) or not isinstance(finding_label, str):
        raise ContractError("input: invalid type")
    if not isinstance(revision, str) or not _REVISION64.fullmatch(revision):
        raise ContractError("revision: expected 64 lowercase hex")
    finding = re.sub(r"-+", "-", re.sub(r"[^A-Za-z0-9]", "-", finding_label)).strip("-")
    if not _FINDING.fullmatch(finding):
        raise ContractError("finding_label: cannot form a finding id")
    approver_ref = re.sub(r"[^A-Za-z0-9_-]", "-", approver)[:80]
    if not _ID.fullmatch(approver_ref):
        raise ContractError("approver: invalid label")
    current = now if now is not None else datetime.now(timezone.utc)
    expires_at = (current + timedelta(seconds=expires_in)).strftime("%Y-%m-%dT%H:%M:%SZ")

    subject = {"repository": repository, "issue": issue, "finding_id": finding, "revision": revision}
    target = {"schema": TARGET_SCHEMA, "target_ref": "lab-target", "environment": "lab",
              "data_class": "synthetic", "revision": revision, "origin": origin}
    approval_id = "apr-" + uuid.uuid4().hex
    common = {"subject": subject, "phase": "baseline", "target_ref": "lab-target",
              "recipe_ref": recipe.get("recipe_ref"), "verifier_ref": "csbc-remediator-scanner",
              "implementer_ref": None}
    request = {"schema": REQUEST_SCHEMA, "request_id": "req-" + uuid.uuid4().hex,
               "approval_ref": approval_id, **common}
    approval = {
        "schema": APPROVAL_SCHEMA, "approval_id": approval_id, "status": "approved",
        "owner_ref": "csbc-operator", "approver_ref": approver_ref, "expires_at": expires_at,
        "scope": {**common, "environment": "lab", "data_class": "synthetic",
                  "identity_ref": "lab-anonymous", "methods": ["GET"], "routes": _paths(recipe),
                  "max_requests": 2, "max_seconds": 30,
                  "target_sha256": record_digest(target), "recipe_sha256": record_digest(recipe)},
    }
    validate_request(request)
    validate_approval(approval)
    # Fail early with the executor's own rules (GET only, exact approved paths, markers, origin), so a
    # recipe that execute() would block never reaches a human approval.
    _target(target, request)
    _recipe(recipe, request, approval)
    return {"request": request, "approval": approval, "target": target, "recipe": recipe}
