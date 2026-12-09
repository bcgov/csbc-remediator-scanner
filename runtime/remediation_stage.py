"""FIX stage glue: propose the remediation step after PROVE, and record what it did (event + remediation.json)."""

import json
import logging
import sqlite3
from urllib.parse import quote

from . import remediation_gate as gate
from .contracts import budget_available, decode_json

LOG = logging.getLogger("csbc.runtime")
TOOL, KIND = gate.TOOL, "remediation"


def confirmed(store, task_id):
    """One entry per confirmed finding (report id, CWE, CVSS, priority) with the recipe Garage confirmed it with."""
    from tools import risk_priority, task_report
    db = str(store.root / "runtime.sqlite3")
    task, nodes, events, evidence = task_report.read_rows(db, task_id)
    task_report.parse(task, nodes, evidence)
    rows = task_report.task_report_md.analyze(task, nodes, events, evidence)["findings"]
    data, recipes = {n["id"]: n["data"] for n in nodes}, {}
    for e in evidence:
        garage, tags = e["inner"].get("garage") or {}, e["inner"].get("tags") or {}
        payload = data.get(e["intent_id"]) or {}
        if e["doc"].get("phase") == "verification" and garage.get("status") == "confirmed" and payload.get("recipe"):
            recipes[tags.get("vulnclass")] = {"recipe": payload["recipe"], "tags": payload.get("tags") or tags,
                                              "ref": garage.get("recipe_ref")}
    out = []
    for row in rows:
        if row.get("slug") in recipes:
            cvss = row.get("cvss") or {}
            prio = risk_priority.assess(row.get("cwe"), None, cvss.get("score"), cvss.get("rating"), cls=row["slug"])
            out.append({"id": row["id"], "slug": row["slug"], "cwe": row.get("cwe"), "cvss": cvss.get("score"),
                        "rating": cvss.get("rating"), "priority": prio["priority"], "what": row["observation"][:120],
                        "garage": "confirmed", **recipes[row["slug"]]})
    return out


def _event(store, task_id, doc):
    with store.transaction():
        store._event(task_id, KIND, json.dumps(doc, sort_keys=True))


def _skipped(store, task_id, why):
    with store.lock:
        seen = store.db.execute("SELECT 1 FROM events WHERE task_id=? AND kind=?", (task_id, KIND)).fetchone()
    if not seen:
        _event(store, task_id, {"outcome": "skipped", "reason": why})


def propose(store, task_id):
    """Queue the gated FIX step when the planner wants to finish, the app has a remediation block and findings
    are confirmed. True when queued; any problem means False (the task just finishes)."""
    try:
        task = store.task(task_id)
        why = ("no target" if not task.get("target") else "no remediation block for this app" if gate.config(task.get("app")) is None
               else "no budget left" if not (budget_available(task["used_rounds"], task["max_rounds"]) and budget_available(task["used_steps"], task["max_steps"])) else None)
        if why:
            _skipped(store, task_id, why)
            return False
        with store.lock:
            done = store.db.execute("SELECT 1 FROM nodes WHERE task_id=? AND kind='intent' AND tool=?", (task_id, TOOL)).fetchone()
        finds = None if done else confirmed(store, task_id)
        if finds:
            store.enqueue(task_id, TOOL, {"findings": finds})
        elif not done:
            _skipped(store, task_id, "no confirmed finding with a recipe")
        return bool(finds)
    except Exception:
        LOG.exception("remediation not queued for task %s", task_id)
        return False


def record(store, task_id, tool, result):
    """FIX event: the PR link and the retest per finding, exactly as the capability measured them."""
    if tool != TOOL:
        return
    doc = decode_json(result["evidence"])
    doc.update(outcome="opened" if doc.get("pr_url") else "refused", reason=doc.get("blocked") or ("" if doc.get("pr_url") else result.get("summary", "")[:200]))
    _event(store, task_id, doc)


def write_file(db_path, task_id, folder):
    """remediation.json next to the report, from the recorded event; nothing recorded means no file."""
    db = sqlite3.connect("file:" + quote(str(db_path).replace("\\", "/")) + "?mode=ro", uri=True)
    try:
        row = db.execute("SELECT message FROM events WHERE task_id=? AND kind=? ORDER BY sequence DESC LIMIT 1", (task_id, KIND)).fetchone()
    finally:
        db.close()
    if row:
        (folder / "remediation.json").write_text(json.dumps(decode_json(row[0]), indent=1, sort_keys=True), encoding="utf-8")
