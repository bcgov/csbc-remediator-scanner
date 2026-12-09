"""Counts-only telemetry kept as `telemetry` events: tool-reported counts, never paths, headers, hashes or bodies."""

import json
import time

from . import remediation_stage, tool_run_record
from .contracts import decode_json

KIND = "telemetry"


def _counts(result):
    """Integers the tool itself reported; None when it reported none (never estimated)."""
    try:
        inner = decode_json(result["evidence"])
    except Exception:
        return None
    garage = inner.get("garage") if isinstance(inner, dict) else None
    if isinstance(garage, dict):
        used = garage.get("requests_used")
        return {"requests": used if isinstance(used, int) else len(inner.get("traffic") or [])}
    records = inner.get("records") if isinstance(inner, dict) else None
    if not isinstance(records, dict):
        return None
    counts = {k: v for k, v in (records.get("counts") or {}).items() if isinstance(v, int)}
    if isinstance(records.get("services"), list):
        counts["services"] = len(records["services"])
    return counts or None


def writeback(store, task_id, intent_id, claim, tool, result):
    """The engine's write-back, then one counts-only event; a telemetry failure never blocks the task."""
    store.writeback(task_id, intent_id, claim, result)
    remediation_stage.record(store, task_id, tool, result)
    try:
        counts = _counts(result)
        with store.transaction():
            store._event(task_id, KIND, json.dumps({"tool": tool, "counts": counts, "verdict": result.get("verdict")}))
            tool_run_record.record(store, task_id, decode_json(result["evidence"]))
    except Exception:
        pass


def build(store):
    """Per UTC day and tool: runs, tool-reported counts and verdicts. Credits stay null (csbc-cnh.8.14)."""
    days = {}
    with store.lock:
        rows = store.db.execute("SELECT created_at,message FROM events WHERE kind=? ORDER BY sequence", (KIND,)).fetchall()
    for created_at, message in rows:
        try:
            item = json.loads(message)
        except ValueError:
            continue
        day = days.setdefault(time.strftime("%Y-%m-%d", time.gmtime(created_at)), {})
        tool = day.setdefault(item["tool"], {"runs": 0, "counts": {}, "verdicts": {}})
        tool["runs"] += 1
        for key, value in (item.get("counts") or {}).items():
            tool["counts"][key] = tool["counts"].get(key, 0) + value
        verdict = str(item.get("verdict"))
        tool["verdicts"][verdict] = tool["verdicts"].get(verdict, 0) + 1
    return {"generated_at": int(time.time()), "by_day": days, "credits": None}
