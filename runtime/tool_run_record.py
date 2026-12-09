"""Facts the task diagram must show per toolbox run: the Rust gate's decision and the container's exit code and duration.
Recorded as 'toolrun' task events by telemetry.writeback; nothing here is estimated (a missing fact stays None)."""
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit

from tools.toolbox import rust_gate

from . import app_knowledge

KIND = "toolrun"


def gate_facts(verdict):
    """The gate decision plus the identity (name, sha256 prefix) of the binary that decided."""
    try:
        sha = hashlib.sha256(Path(rust_gate.DEFAULT_BINARY).read_bytes()).hexdigest()[:12]
    except OSError:
        sha = None
    return {**(verdict or {}), "binary": "csbc-toolbox-gate", "sha": sha}


def container_facts(bundle_dir, tool_id, seconds):
    """Exit code from the toolbox run record (evidence/<tool>-run.json); duration measured around the run."""
    try:
        doc = json.loads((Path(bundle_dir) / "evidence" / f"{tool_id}-run.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        doc = {}
    ref, run_id = doc.get("image_ref"), doc.get("run_id")
    container = f"{'csbc-toolbox-' + str(run_id)} image {ref}" if run_id and ref else None
    return {"exit": doc.get("returncode"), "timed_out": doc.get("timed_out"), "seconds": round(seconds, 1), "container": container,
            **({"stderr_tail": doc["stderr_tail"]} if doc.get("stderr_tail") else {})}


def record(store, task_id, inner):
    """One 'toolrun' event per scan result that carries a toolrun fact; other tools write nothing."""
    run = inner.get("toolrun") if isinstance(inner, dict) else None
    if isinstance(run, dict):
        store._event(task_id, KIND, json.dumps(run, sort_keys=True))
        store_routes(store, task_id, inner)
        known_routes(store, task_id)
    if isinstance(inner, dict) and isinstance(inner.get("pygate"), dict):
        store._event(task_id, "pygate", json.dumps(inner["pygate"], sort_keys=True))


ROUTE_CAP = 20  # route rows kept per app, so coverage (cut at 50, uncovered first) never hides covered rows


def store_routes(store, task_id, inner):
    """Keep the routes this scan saw as 'route' assets of its app, so a linked app (same_app_as) can read them."""
    app = store._task(task_id)["app"]
    for asset in (inner.get("records") or {}).get("assets") or []:
        path = urlsplit(asset["uri"]).path if isinstance(asset, dict) and asset.get("kind") == "route" and isinstance(asset.get("uri"), str) else ""
        if path and store.db.execute("SELECT COUNT(*) FROM assets WHERE app=? AND kind='route'", (app,)).fetchone()[0] < ROUTE_CAP:
            store.db.execute("INSERT OR IGNORE INTO assets(id,app,asset_key,kind,label) VALUES(?,?,?,?,?)",
                             (store._asset_id(app, "route:" + path), app, "route:" + path, "route", path))


def known_routes(store, task_id):
    """One 'known_routes' event: which routes this task read from the linked app (same_app_as), or that none is linked."""
    app = store._task(task_id)["app"]
    linked = app_knowledge.of(app)
    rows = store.db.execute("SELECT label FROM assets WHERE app=? AND kind='route'", (linked,)).fetchall() if linked != app else []
    store._event(task_id, "known_routes", json.dumps({"app": app, "linked": linked if linked != app else None, "routes": sorted(str(r[0]) for r in rows)[:20]}))
