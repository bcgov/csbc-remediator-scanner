"""While a task runs, rebuild its Archify diagram each time its stage changes (display only, never blocks)."""

import hashlib
import json
import logging
import threading

from . import task_diagram

LOG = logging.getLogger("csbc.reports")
_LOCK, _BUILDS, _SEEN, _DIGESTS = threading.Lock(), {}, {}, {}


def content_version(html):
    """?v= follows the diagram bytes, not the file time: Archify rewriting identical output must not reload the iframe."""
    st = html.stat()
    cached = _DIGESTS.get(html)
    if cached is None or cached[0] != st.st_mtime_ns:
        cached = _DIGESTS[html] = (st.st_mtime_ns, hashlib.sha1(html.read_bytes()).hexdigest()[:16])
    return cached[1]


def stage_key(data):
    """Changes when a layer box gets its record or the task moves FIND -> PROVE -> FIX."""
    return json.dumps([data["task"]["status"], data["graph"], len(data["stage_events"])], sort_keys=True)


def refresh(store, task_id, folder, token=""):
    """Start one background build if the stage changed and none is running; return the newest live URL or None."""
    live = folder / "live"
    try:
        with _LOCK:
            running = _BUILDS.get(task_id)
            if running is None or running.poll() is not None:
                data = task_diagram.collect(store.root / "runtime.sqlite3", task_id, folder)
                key = stage_key(data)
                if _SEEN.get(task_id) != key and not (folder / "task-diagram.html").is_file():
                    live.mkdir(parents=True, exist_ok=True)
                    (live / "task-diagram.data.json").write_text(json.dumps(data), encoding="utf-8")
                    _BUILDS[task_id], _SEEN[task_id] = task_diagram.archify_async(live), key
    except Exception:
        LOG.exception("live task diagram not started")
    html = live / "task-diagram.html"
    if html.is_file():
        return f"/task-diagram/{task_id}.{task_diagram.sign(token, task_id)}?v={content_version(html)}&theme=dark"
    return None
