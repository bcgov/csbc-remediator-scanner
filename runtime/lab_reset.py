"""Restart a synthetic lab container so its state is fresh: by the DEV button and automatically before a
run whose approved scope may change data. A failed restart aborts the run (fail closed)."""

import subprocess

from . import portfolio
from .contracts import RuntimeFault
from .method_catalog import SAFE


def restart(app, action="dev_reset_app"):
    """Restart the app's lab container and audit it. True when docker succeeded."""
    from . import admin_write  # deferred: admin_write reaches health -> capabilities -> garage2_run -> here
    try:
        done = subprocess.run(["docker", "restart", app["lab_container"]], shell=False,
                              capture_output=True, text=True, timeout=60, check=False)
    except subprocess.TimeoutExpired:
        admin_write.audit(action, "dev", {"app": app["id"], "ok": False, "timeout": True})
        return False
    admin_write.audit(action, "dev", {"app": app["id"], "ok": done.returncode == 0})
    return done.returncode == 0


def before_run(scope, others_running=0):
    """Auto reset before a run with any state-changing method; on by default, per app `auto_reset`."""
    if set(scope.get("methods") or ()) <= SAFE:
        return
    app = next((a for a in portfolio.load()["apps"] if a.get("lab_container") == scope.get("lab_container")
                and a.get("scannable") and a.get("data_class") == "synthetic"), None)
    if app is None:
        raise RuntimeFault("State-changing methods only run on a synthetic lab app.", "lab_reset_refused")
    if others_running:  # a restart would wipe the lab under another running task
        from . import admin_write
        admin_write.audit("auto_reset_skipped", "dev", {"app": app["id"], "others_running": others_running})
        return
    if app.get("auto_reset", True) and not restart(app, "auto_reset_app"):
        raise RuntimeFault("The lab could not be reset before this run.", "lab_reset_failed")
