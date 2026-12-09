"""The active-scan rules: which tool a ZAP mode runs, and which apps may take an attack-traffic scan."""

from . import portfolio
from .contracts import RuntimeFault
from .method_catalog import scan_modes

ACTIVE_MODE = "zap_full_active"
NOTICE = "This check sends attack traffic and may change data in the app."


def resolve_mode(app_id, mode):
    """An explicit mode is kept; no mode on an app with active_scan ON means the active scan."""
    return mode or (ACTIVE_MODE if allowed(app_id) else None)


def zap_tool(mode, app_id=None):
    """The catalog tool a ZAP mode runs; no mode means the passive baseline unless the app allows active."""
    mode = resolve_mode(app_id, mode)
    entry = scan_modes().get(mode) if isinstance(mode, str) else None
    return entry["tool"] if entry and entry["tool"].startswith("zap") else "zap_baseline"


def allowed(app_id):
    """True only for an app whose portfolio entry sets active_scan to true."""
    app = next((a for a in portfolio.load()["apps"] if a.get("id") == app_id), None)
    return bool(app and app.get("scannable") and app.get("active_scan") is True)


def refuse_unless_allowed(app_id, mode):
    """Runs before any approval card exists, so a refused app never reaches a human."""
    if zap_tool(mode) == ACTIVE_MODE and not allowed(app_id):
        raise RuntimeFault("This kind of check is not allowed for this application. "
                           "Only lab applications can be tested this way.", "active_scan_refused")
