"""The per-task layered diagram: the data the page needs, and the saved end-to-end copy next to the report.

Archify (tools/archify_task.mjs) draws it into ops/reports/<id>/task-diagram.html. Only records the task already has are read; display only."""

import hashlib
import hmac
import json
import logging
import os
import shutil
import sqlite3
import subprocess
from pathlib import Path
from urllib.parse import quote

LOG = logging.getLogger("csbc.reports")
ARCHIFY_SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "archify_task.mjs"
STAGE_KINDS = ("disclosure", "layer_reads", "approval_preapproved", "approval_granted", "approval_consumed", "telemetry", "agent_why", "hypothesis", "toolrun", "planner_run", "pygate", "remediation")


def report_sha(folder):
    try:
        return hashlib.sha256((Path(folder) / "report.json").read_bytes()).hexdigest()
    except OSError:
        return None


def remediation(folder):
    """The fix record next to the report (remediation.json: pr_url, pr_number, retest); None if there is none."""
    try:
        data = json.loads((Path(folder) / "remediation.json").read_text(encoding="utf-8"))
        return {k: data.get(k) for k in ("pr_url", "pr_number", "retest")} if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def stage_events(events):
    return [{"kind": e["kind"], "message": e["message"], "at": e["created_at"]} for e in events if e["kind"] in STAGE_KINDS]


def sign(token, task_id):
    return hmac.new(token.encode(), b"task-diagram:" + task_id.encode(), "sha256").hexdigest()[:32]


def extras(store, task_id, token=""):
    """diagram_url is a path signed with the API token: an iframe cannot send the Authorization header."""
    from . import report_store
    folder = report_store.reports_dir(store) / task_id
    from . import task_diagram_live
    live = task_diagram_live.refresh(store, task_id, folder, token)
    done = (folder / "task-diagram.html").is_file() and not (folder / "task-diagram.data.json").exists()
    return {"stage_events": stage_events(store.events(task_id)), "report_sha": report_sha(folder),
            "remediation": remediation(folder), "diagram_url": f"/task-diagram/{task_id}.{sign(token, task_id)}?theme=dark" if done else live}


def archify_async(folder):
    """Archify draws the final diagram in a separate process; the report never waits for it."""
    if shutil.which("node") and ARCHIFY_SCRIPT.is_file():
        chrome = Path.home() / ".cache/ms-playwright/chromium-1255/chrome-linux64/chrome"
        env = {"ARCHIFY_CHROME": str(chrome), **os.environ, "ARCHIFY_CHROME_NO_SANDBOX": "1"}
        return subprocess.Popen(["node", str(ARCHIFY_SCRIPT), str(folder)], env=env, start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def collect(db_path, task_id, folder):
    """The saved records one diagram is drawn from (read-only)."""
    db = sqlite3.connect("file:" + quote(str(db_path).replace("\\", "/")) + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    try:
        task = dict(db.execute("SELECT id, status, planner FROM tasks WHERE id=?", (task_id,)).fetchone())
        marks = ",".join("?" * len(STAGE_KINDS))
        events = [dict(r) for r in db.execute(f"SELECT kind, message FROM events WHERE task_id=? AND kind IN ({marks}) ORDER BY sequence", (task_id, *STAGE_KINDS))]
        graph = [dict(r) for r in db.execute("SELECT kind, label, state FROM nodes WHERE task_id=? ORDER BY rowid", (task_id,))]
    finally:
        db.close()
    return {"task": task, "graph": graph, "stage_events": events, "report_sha": report_sha(folder),
            "remediation": remediation(folder)}


def save(db_path, task_id, folder):
    """Write the diagram data into the report folder and start Archify, which writes task-diagram.html. Never raises: the report must not depend on it."""
    try:
        data = collect(db_path, task_id, folder)
        (Path(folder) / "task-diagram.data.json").write_text(json.dumps(data), encoding="utf-8")
        archify_async(folder)
    except Exception:
        LOG.exception("task diagram not saved")
