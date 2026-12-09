"""Runs the slow DEV connection checks (Copilot CLI, Spark local model) in a background thread."""

import threading
from datetime import datetime, timezone

from . import admin_write, agent_models, dev_copilot_check, dev_local_model_check
from .contracts import RuntimeFault

MODULES = {"copilot": dev_copilot_check, "local": dev_local_model_check}
_LOCK = threading.Lock()
_RUNNING = {}


def _run(kind, root, name):
    try:
        MODULES[kind].check(root, name)
    except Exception:  # the thread must always release the slot
        pass
    finally:
        with _LOCK:
            _RUNNING.pop(kind, None)


def start(kind, root, data):
    """Return (http_status, body); 202 when a check thread was started, 409 when one is running."""
    name = data.get("name")
    if not isinstance(name, str) or not admin_write.APPROVER_NAME.fullmatch(name.strip()):
        raise RuntimeFault(admin_write.NAME_RULE, "invalid_request")
    model = agent_models.selected(kind)
    with _LOCK:
        if kind in _RUNNING:
            return 409, {"error": "check already running"}
        started = datetime.now(timezone.utc).isoformat(timespec="seconds")
        _RUNNING[kind] = started
    try:
        threading.Thread(target=_run, args=(kind, root, name.strip()), daemon=True).start()
    except Exception:
        with _LOCK:
            _RUNNING.pop(kind, None)
        raise
    return 202, {"state": "running", "started_at": started, "model": model}


def last(kind, root):
    out = dict(MODULES[kind].last(root))
    with _LOCK:
        started = _RUNNING.get(kind)
    out["running"] = started is not None
    if started:
        out["started_at"] = started
    return out
