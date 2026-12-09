"""Own-path (custom_path) steps: grant check, run budget and the mandatory improvised events.
A custom step is a normal verify_candidate dispatch (GET/HEAD, human approval per step) plus a `why`.
The check runs inside the same store transaction that queues the step, so a refusal leaves nothing behind."""

from . import dev_subject, portfolio
from .capability_base import VERIFY_TOOL
from .contracts import RuntimeFault, decode_json
from .custom_path_scope import CUSTOM_TOOL, LIMITS, scope_for_custom_path
from .store_preapproval import find_match
from .store_sql import CUSTOM_RUNS_SQL


def _requests_used(db, task_id):
    """Sum of requests_used already spent by this task's own verify_candidate evidence, best-effort:
    an unreadable row counts as 0 spent rather than blocking the whole grant on a parsing failure."""
    total = 0
    for (body,) in db.execute(
            "SELECT e.body FROM evidence e JOIN nodes n ON n.id=e.intent_id "
            "WHERE e.task_id=? AND n.tool=?", (task_id, VERIFY_TOOL)).fetchall():
        try:
            total += decode_json(decode_json(body)["evidence"])["garage"].get("requests_used") or 0
        except (RuntimeFault, KeyError, TypeError, AttributeError):
            pass
    return total

STEP_KIND, SUMMARY_KIND = "improvised", "improvised_summary"
DEV_MAX_REQUESTS = 500  # DEV: one budget for lab and OpenShift apps, enough for a full scan


def record_step(store, task, tool, why, intent_id):
    """Refuse unless an active grant covers this app and its run and step budgets allow one more step."""
    if tool != VERIFY_TOOL:  # scans declare far more requests than a grant allows: never a "mixed" step
        raise RuntimeFault("Only verify_candidate may be an own-path step; scans stay catalog tools.",
                           "invalid_agent_decision")  # engine_tick turns this into a referee strike, not a block
    app = next((a for a in portfolio.load()["apps"] if a["id"] == task["app"] and a.get("scannable")), None)
    grant = find_match(CUSTOM_TOOL, scope_for_custom_path(app), store.clock()) if app else None
    if grant is None and app and app.get("mode") == "oc_tunnel" and dev_subject.current(store.root):
        grant = {"id": f"dev-oc-{app['id']}"}  # DEV: an OpenShift app gets the lab's own-path grant, no click
    if grant is None:
        raise RuntimeFault("No active own-path grant covers this application.", "custom_path_not_granted")
    db = store.db
    db.execute(CUSTOM_RUNS_SQL)  # IF NOT EXISTS: databases created before this table get it on first use
    budget = DEV_MAX_REQUESTS if dev_subject.current(store.root) else LIMITS["max_requests"]
    if _requests_used(db, task["id"]) >= budget:
        raise RuntimeFault("This own-path task used its request budget already.", "custom_path_requests_exhausted")
    row = db.execute("SELECT steps FROM custom_path_runs WHERE grant_id=? AND task_id=?",
                     (grant["id"], task["id"])).fetchone()
    if row is None:
        runs = db.execute("SELECT COUNT(*) FROM custom_path_runs WHERE grant_id=?", (grant["id"],)).fetchone()[0]
        if runs >= LIMITS["max_runs_per_grant"]:
            raise RuntimeFault("This own-path grant has used all its runs.", "custom_path_runs_exhausted")
        db.execute("INSERT INTO custom_path_runs(grant_id,task_id,steps) VALUES(?,?,1)", (grant["id"], task["id"]))
        steps = 1
    elif row[0] >= LIMITS["max_steps"]:
        raise RuntimeFault("This task used all its own-path steps.", "custom_path_steps_exhausted")
    else:
        steps = row[0] + 1
        db.execute("UPDATE custom_path_runs SET steps=? WHERE grant_id=? AND task_id=?",
                   (steps, grant["id"], task["id"]))
    store._event(task["id"], STEP_KIND, f"Own path step {steps} of {LIMITS['max_steps']} ({intent_id[:8]}): {why} "
                         f"[request budget {budget}{' DEV, same for lab and OC' if budget == DEV_MAX_REQUESTS else ''}]")


def _events(db, task_id):
    return db.execute("SELECT kind,message FROM events WHERE task_id=? AND kind IN (?,?) ORDER BY sequence",
                      (task_id, STEP_KIND, SUMMARY_KIND)).fetchall()


def close_summary(store, task_id, outcome):
    """Call inside the closing transaction of every task end: one summary, never with an empty reason."""
    rows = _events(store.db, task_id)
    if not rows or any(kind == SUMMARY_KIND for kind, _ in rows):
        return
    reason = "; ".join(part for part in (message.split(": ", 1)[-1].strip() for _, message in rows) if part)
    if not reason:
        raise RuntimeFault("An own-path task cannot close without saying what was tried and why.",
                           "improvised_summary_required")
    store._event(task_id, SUMMARY_KIND, f"Own path used {len(rows)} step(s); the task ended {outcome}. "
                                        f"What was tried and why: {reason}")


def own_path(db, task_id):
    """None when the task never left the catalog; else the step count and the closing summary (or None)."""
    rows = _events(db, task_id)
    steps = [message for kind, message in rows if kind == STEP_KIND]
    summary = next((message for kind, message in rows if kind == SUMMARY_KIND), None)
    return {"steps": len(steps), "summary": summary} if steps else None
