"""Records what PROVE needs to show for one verify_candidate: the hypothesis (claim), the refutation
result (the Garage detail 'survived:X/Y' or 'refutation_void:...'), the verdict, and the severity/CVSS
the agent rated separately (CVSS rates severity, not truth). Only recorded data; missing stays null."""
import json

from .contracts import decode_json


def _scored(vector):
    """Score and rating computed from the vector by the report's cvss helper; None if not scorable."""
    from tools.task_report_std import cvss
    c = cvss(vector)
    return {"score": c["score"], "rating": c["rating"]} if c else None


def record(store, task_id, payload):
    """Update the task verdict, then log the hypothesis record as a 'hypothesis' task event."""
    store.db.execute("UPDATE tasks SET verdict=? WHERE id=?", (store._verification_verdict(task_id), task_id))
    inner = decode_json(payload.get("evidence") or "{}")
    garage, tags = inner.get("garage") or {}, inner.get("tags") or {}
    claim = garage.get("claim") or (garage.get("hypothesis") or {}).get("claim")
    store._event(task_id, "hypothesis", json.dumps({
        "claim": claim, "status": garage.get("status"), "confidence": payload.get("confidence") or garage.get("confidence"), "detail": garage.get("reason"),
        "subject": f"{tags.get('vulnclass')}/{tags.get('severity')}",
        "severity": tags.get("severity"),
        "origin": tags.get("origin"), "based_on": tags.get("based_on"), "cvss": tags.get("cvss"), "cvss_scored": _scored(tags.get("cvss"))}, sort_keys=True))
