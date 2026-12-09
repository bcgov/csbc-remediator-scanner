"""POST /api/admin/decisions: the owner approves or denies one verification from the admin web.
The click carries the scope hash the person read; the decision itself is the store's, unchanged."""

from . import admin_write
from .contracts import RuntimeFault
from .store_preapproval import VERIFY_TOOL


def decide(data, store, audit_log=admin_write.AUDIT_LOG):
    name = admin_write.actor(data)
    approval_id, seen_hash, decision = data.get("approval_id"), data.get("scope_sha256"), data.get("decision")
    if not isinstance(approval_id, str) or not isinstance(seen_hash, str):
        raise RuntimeFault("Name the approval and the request you read.", "invalid_request")
    row = next((a for a in store.approvals() if a["id"] == approval_id), None)
    if row is None:
        raise RuntimeFault("Approval was not found.", "not_found")
    if row["tool"] != VERIFY_TOOL:
        raise RuntimeFault("Scans are pre-approved in Governance, not decided here.", "invalid_request")
    if row["scope_sha256"] != seen_hash:
        raise RuntimeFault("The request changed. Reload the page and read it again.", "conflict")
    with admin_write.WRITE_LOCK:
        done = store.decide_approval(approval_id, decision, name)
        admin_write.audit("decide_verification", name, {
            "approval_id": approval_id, "task_id": row["task_id"], "decision": decision,
            "scope_sha256": seen_hash}, audit_log)
    return {"id": done["id"], "status": done["status"]}
