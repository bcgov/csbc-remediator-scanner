"""DEV switch for the model tunnel (the local model server): runs the fixed script bin/projects/model_tunnel.sh."""

import json
import os
import subprocess
import urllib.request
from pathlib import Path

from . import admin_write
from .contracts import RuntimeFault

SCRIPT = Path(__file__).resolve().parents[1] / "bin" / "projects" / "model_tunnel.sh"
MODELS_URL = (os.environ.get("CSBC_LLM_URL") or "http://127.0.0.1:18100/v1").strip().rstrip("/") + "/models"


def run(action):
    """Fixed argv, no shell. Own session, so a tunnel started here survives a scanner restart."""
    try:
        done = subprocess.run(["/bin/bash", str(SCRIPT), action], stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=20, check=False,
                              start_new_session=True)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.returncode


def model():
    """The loaded model id from the Spark model server, or '' when it does not answer."""
    try:
        with urllib.request.urlopen(MODELS_URL, timeout=2) as response:
            models = json.load(response).get("data", [])
    except (OSError, ValueError, AttributeError):
        return ""
    loaded = [m.get("id", "") for m in models if (m.get("status") or {}).get("value") == "loaded"]
    return (loaded or [""])[0]


def status():
    up = run("status") == 0
    return {"up": up, "model": model() if up else ""}


def handle(data):
    """POST /api/dev/spark-tunnel body -> response dict (RuntimeFault on a bad request)."""
    name = admin_write.actor(data)
    action = data.get("action")
    if action not in ("start", "stop"):
        raise RuntimeFault("action must be start or stop.", "invalid_request")
    code = run(action)
    result = "failed" if code != 0 else "started" if action == "start" else "stopped"
    admin_write.audit("spark_tunnel", name, {"action": action, "result": result})
    return {"action": action, "result": result, **status()}
