"""DEV switch for the OpenShift tunnel: runs the fixed script bin/projects/csbc_oc_tunnels.sh start|stop."""

import os
import re
import subprocess
from pathlib import Path

from . import admin_write
from .contracts import RuntimeFault
from .oc_status import oc_status

SCRIPT = Path(__file__).resolve().parents[1] / "bin" / "projects" / "csbc_oc_tunnels.sh"
SERVER = os.environ.get("CSBC_OC_SERVER", "https://api.cluster.example.com:6443")
TOKEN = re.compile(r"[A-Za-z0-9_~.-]{20,200}")
LOG = SCRIPT.parents[2] / "ops" / "runtime" / "oc_tunnels.log"


def run(action):
    """Fixed argv, no shell. 'start' stays in the background; 'stop' returns its one-line answer."""
    argv = ["/bin/bash", str(SCRIPT), action]
    if action == "start":
        subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
        return "starting"
    done = subprocess.run(argv, capture_output=True, text=True, timeout=20, check=False)
    return done.stdout.strip() or "stopped"


def status():
    lines = LOG.read_text(encoding="utf-8", errors="replace").splitlines() if LOG.is_file() else []
    return {"status": oc_status(), "login_expired": bool(lines) and "OC login expired" in lines[-1]}


def login(token):
    """oc login with a fixed argv, no shell. The token is only in the argv of this call; output is never returned."""
    if not isinstance(token, str) or not TOKEN.fullmatch(token):
        raise RuntimeFault("Token format invalid (20-200 chars of A-Z a-z 0-9 _ ~ . -).", "invalid_request")
    try:
        done = subprocess.run(["oc", "login", f"--server={SERVER}", "--token=" + token],
                              capture_output=True, text=True, timeout=30, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return done.returncode == 0


def whoami():
    try:
        done = subprocess.run(["oc", "whoami"], capture_output=True, text=True, timeout=10, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""


def handle(data):
    """POST /api/dev/tunnel body -> response dict (RuntimeFault on a bad request). The token is never kept."""
    name = admin_write.actor(data)
    action = data.get("action")
    if action == "login":
        ok = login(data.get("token"))
        result = "ok" if ok else "failed"
        admin_write.audit("oc_tunnel", name, {"action": "oc_login", "result": result})
        if not ok:
            return {"action": "login", "result": result, **status()}
        run("stop")
        run("start")
        return {"action": "login", "result": result, "logged_in_as": whoami(), **status()}
    if action not in ("start", "stop"):
        raise RuntimeFault("action must be start, stop or login.", "invalid_request")
    result = run(action)
    admin_write.audit("oc_tunnel", name, {"action": action, "result": result})
    return {"action": action, "result": result, **status()}
