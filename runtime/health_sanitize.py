"""Engine health sanitization: find and clean unhealthy runtime state. The checks are read-only
for the health report; sweep() actively clears orphaned scratch. No task state is ever changed."""
import os
import shutil
import tempfile
import time

from .health_checks import DEGRADED, HEALTHY, UNKNOWN, check

STUCK_SECONDS = 1800   # a task left awaiting a human or running longer than this is flagged
GRAPH_WARN_NODES = 60  # a task graph this large risks the bounded planner prompt (it may be trimmed)
ORPHAN_SECONDS = 120   # only scratch older than this is swept, so a concurrent live run is never nuked
RUNS_DIR = os.path.join(tempfile.gettempdir(), "csbc-toolbox-runs")


def _old(path):
    try:
        return time.time() - os.path.getmtime(path) > ORPHAN_SECONDS
    except OSError:
        return False


def _report_tmp(store):
    try:
        return [str(p) for p in (store.root.parent / "reports").glob(".tmp-*") if p.is_dir() and _old(p)]
    except OSError:
        return []


def _run_orphans():
    try:
        return [p for name in os.listdir(RUNS_DIR) for p in [os.path.join(RUNS_DIR, name)] if _old(p)]
    except OSError:
        return []


def sweep(store):
    """Remove orphaned toolbox run dirs and half-written .tmp report folders. Returns counts.
    Only scratch outside the data directory is touched; task records and reports are left intact."""
    runs, tmp = _run_orphans(), _report_tmp(store)
    for path in runs + tmp:
        shutil.rmtree(path, ignore_errors=True)
    return {"toolbox_runs": len(runs), "report_tmp": len(tmp)}


def temp_check(store):
    count = len(_run_orphans()) + len(_report_tmp(store))
    if count == 0:
        return check("Temp scratch", HEALTHY, "no orphaned toolbox runs or report temp dirs")
    return check("Temp scratch", DEGRADED, f"{count} orphaned scratch dir(s); run Sanitize to clear")


def lock_check(store):
    try:
        held = (store.root / "process.lock").read_text(encoding="utf-8").strip()
    except OSError:
        return check("Storage lock", UNKNOWN, "lock file not readable")
    mine = str(os.getpid())
    if held == mine:
        return check("Storage lock", HEALTHY, f"held by this engine (PID {mine})")
    return check("Storage lock", DEGRADED, f"lock names PID {held or 'none'}, not this engine (PID {mine})")


def stuck_check(store, now=None):
    now = time.time() if now is None else now
    try:
        rows = store.db.execute(
            "SELECT status, COUNT(*) n FROM tasks WHERE status IN ('awaiting_approval','running','pausing') "
            "AND ? - updated_at > ? GROUP BY status", (now, STUCK_SECONDS)).fetchall()
    except Exception:
        return check("Stuck tasks", UNKNOWN, "could not read tasks")
    if not rows:
        return check("Stuck tasks", HEALTHY, "no task stalled past the threshold")
    detail = ", ".join(f"{row['n']} {row['status']}" for row in rows)
    return check("Stuck tasks", DEGRADED, f"{detail} for over {STUCK_SECONDS // 60} min; review or cancel")


def graph_check(store):
    try:
        rows = store.db.execute(
            "SELECT t.id FROM tasks t JOIN nodes n ON n.task_id=t.id "
            "WHERE t.status IN ('running','queued','awaiting_approval') "
            "GROUP BY t.id HAVING COUNT(n.id) >= ?", (GRAPH_WARN_NODES,)).fetchall()
    except Exception:
        return check("Task graph size", UNKNOWN, "could not read nodes")
    if not rows:
        return check("Task graph size", HEALTHY, "no active task near the planner prompt limit")
    return check("Task graph size", DEGRADED,
                 f"{len(rows)} active task(s) with >= {GRAPH_WARN_NODES} nodes; the planner prompt may be trimmed")


def checks(store):
    """Every sanitization check, for the health report's operations section."""
    return [lock_check(store), temp_check(store), stuck_check(store), graph_check(store)]
