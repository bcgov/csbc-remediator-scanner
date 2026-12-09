"""Planner re-ask and task finish for signal_coverage: explore deeper while budget remains,
and record in the event log when a candidate stayed unverified."""

from . import gate_ledger, known_classes, method_catalog, remediation_stage, scan_active as active
from .contracts import budget_available
from .contract_decision import Decision
from .signal_coverage import _nodes, pending


def _unused_modes(graph):
    used = {(n.get("payload") or {}).get("mode") for n in _nodes(graph, "intent")}
    try:
        return [m for m, v in sorted(method_catalog.scan_modes().items())
                if m not in used and v.get("profile") != "active"]
    except Exception:
        return []


def _budget(task):
    return budget_available(task["used_rounds"], task["max_rounds"]) and budget_available(task["used_steps"], task["max_steps"])


def _active_missing(snapshot):
    """True when the app allows active scan and no ZAP scan of this task ran as zap_full_active."""
    graph, task = snapshot["graph"], snapshot["task"]
    ran = any(n.get("tool") == "scan_zap" and active.resolve_mode(task["app"], (n.get("payload") or {}).get("mode")) == active.ACTIVE_MODE
              for n in _nodes(graph, "intent"))
    return bool(task.get("target")) and active.allowed(task["app"]) and not ran


def nudge(snapshot):
    """Text for one re-ask when the planner wants to finish but work and budget remain, else ''."""
    graph, task = snapshot["graph"], snapshot["task"]
    if not _budget(task):
        return ""
    left = pending(graph)
    if left:
        return "\nYou may not finish yet: no verify_candidate covers these signals: " + "; ".join(left) + ".\n"
    known = known_classes.uncovered(graph, task["app"])
    if known:
        return ("\nThis app had these finding classes confirmed before and no verify_candidate of this task covers them: "
                + "; ".join(known) + ". Propose a Garage recipe for each one the scan facts or responses can support "
                "(a signal is not required), or finish if none applies.\n")
    allowed = {name for _, name in gate_ledger.next_modes(snapshot)}  # never nudge toward a step the repeat guard refuses
    modes = [m for m in _unused_modes(graph) if m in allowed]
    if modes:
        return ("\nBudget remains. Before finishing, run one scan with a mode not used yet (" + ", ".join(modes)
                + ") or scan a discovered route; finish only if none applies.\n")
    return ""


STALL_LIMIT = 5


def retry(snapshot, ask):
    """Ask; while the planner wants to finish with signals lacking a verdict and budget remains, re-ask
    with the pending list, up to STALL_LIMIT finishes in a row (then finish: recorded as agent stopped)."""
    decision = ask()
    if not snapshot["task"].get("target"):
        return decision
    for _ in range(STALL_LIMIT):
        more = nudge(snapshot) if decision.action == "finish" else ""
        if not more:
            break
        decision = ask(more)
    if decision.action == "finish" and _budget(snapshot["task"]) and _active_missing(snapshot):
        # Rule "find all you can": an app that allows active scan gets zap_full_active at least once.
        return Decision("dispatch", "scan_zap", {"mode": active.ACTIVE_MODE,
                        "scan_why": "Engine rule: active scan is allowed for this app, so zap_full_active runs once per task."})
    return decision


def finish(store, task_id):
    """Complete the task; say in the event log when a candidate stayed unverified. With confirmed findings and an
    app remediation block, the FIX step (gated) is queued first and the task finishes on the next planner turn."""
    task = store.task(task_id)
    if _budget(task) and _active_missing({"task": task, "graph": store.graph(task_id)}):
        # Referee stops (strikes) end here too: the active scan still runs once per task.
        store.enqueue(task_id, "scan_zap", {"mode": active.ACTIVE_MODE, "scan_why": "Engine rule: active scan is allowed for this app, so zap_full_active runs once per task."})
        return store.next_tick(task_id)
    if remediation_stage.propose(store, task_id):
        return store.next_tick(task_id)
    left = pending(store.graph(task_id))
    if left:
        task = store.task(task_id)
        why = "budget" if not _budget(task) else "agent stopped"
        with store.transaction():
            store._event(task_id, "unverified_candidate", "Candidate left unverified (reason: " + why + "): " + "; ".join(left))
    return store.complete(task_id)
