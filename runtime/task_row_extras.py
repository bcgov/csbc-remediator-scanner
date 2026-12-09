"""Per-task findings counts and FIX state for the GET /api/tasks list, from the same records the live card reads."""
import json

from . import report_store, task_diagram

SEVERITIES = ("critical", "high", "medium", "low")


def findings(store, task_id):
    """C/H/M/L of confirmed findings, one per subject (as the live card dedupes); None without hypotheses."""
    with store.lock:
        rows = store.db.execute("SELECT message FROM events WHERE task_id=? AND kind='hypothesis'", (task_id,)).fetchall()
    best, seen = {}, False
    for (message,) in rows:
        try:
            data = json.loads(message)
        except ValueError:
            continue
        if not isinstance(data, dict):
            continue
        seen = True
        key = data.get("subject") or message
        best[key] = (best.get(key, (False, None))[0] or data.get("status") == "confirmed", data.get("severity"))
    if not seen:
        return None
    counts = {name: 0 for name in SEVERITIES}
    for confirmed, severity in best.values():
        if confirmed and severity in counts:
            counts[severity] += 1
    return {**counts, "confirmed": sum(counts.values())}


def extras(store, task_id):
    folder = report_store.reports_dir(store) / task_id
    return {"findings": findings(store, task_id), "remediation": task_diagram.remediation(folder),
            "report_sha": task_diagram.report_sha(folder)}
