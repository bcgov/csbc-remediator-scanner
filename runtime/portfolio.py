"""The app portfolio the launch screen offers (config/portfolio.json): its sources and apps, and
the server-side translation of a picked app into a goal and a lab container. The browser never
sends a goal or a container name; it sends an app id and the person's disclosure."""

import json
import re
from pathlib import Path

from .contracts import FIXTURES, RuntimeFault
from . import oc_app
from .oc_status import oc_status, with_live

PORTFOLIO_FILE = Path(__file__).resolve().parents[1] / "config" / "portfolio.json"
GOAL_TEMPLATE = "Assess {name}"
MAX_NAME_LENGTH = 64
EXECUTOR_NAME = re.compile(rf"[A-Za-z0-9@_. -]{{1,{MAX_NAME_LENGTH}}}")  # same shape as the approver label
DEFAULT_FIXTURE = FIXTURES[0]  # unused when a lab container is set, but a task always names one
SOURCE_KEYS = {"id", "label", "enabled"}
APP_KEYS = {"id", "name", "source", "scannable"}
SCAN_MODES = ("lab", "owned_local")  # lab: placeholder approval; owned_local: a real approval for a local app
DEFAULT_PROFILE = (True, "synthetic")  # tasks without a portfolio app (DEV launches) scan the synthetic lab


def _well_formed(portfolio):
    sources, apps = portfolio["sources"], portfolio["apps"]
    return (all(SOURCE_KEYS <= set(item) for item in sources)
            and all(APP_KEYS <= set(item) for item in apps)
            and all(oc_app.well_formed(item) if item.get("mode") == oc_app.MODE else
                    item.get("lab_container") and item.get("mode") in SCAN_MODES and item.get("data_class")
                    for item in apps if item["scannable"]))


def load(path=PORTFOLIO_FILE):
    """Read the portfolio; any missing file, key or container for a scannable app is a refusal."""
    try:
        with open(path, encoding="utf-8") as handle:
            portfolio = json.load(handle)
        if not _well_formed(portfolio):
            raise ValueError("portfolio shape")
        return {"sources": list(portfolio["sources"]), "apps": list(portfolio["apps"])}
    except (OSError, ValueError, KeyError, TypeError):
        raise RuntimeFault("The app portfolio file is missing or invalid.", "portfolio_invalid") from None


def public_view(portfolio):
    """What the launch screen may see: no container names."""
    apps = [with_live(app, {key: app[key] for key in ("id", "name", "source", "scannable")})
            for app in portfolio["apps"]]
    return {"sources": [dict(s, badge=oc_status()) if s["id"] == "openshift" else s for s in portfolio["sources"]],
            "apps": apps}


def _find(items, item_id):
    return next((item for item in items if item.get("id") == item_id), None)


def _executor_name(data):
    name = data.get("executor_name")
    if data.get("disclosure_accepted") is not True:
        raise RuntimeFault("Accept the disclosure before launching.", "disclosure_required")
    if not isinstance(name, str) or not EXECUTOR_NAME.fullmatch(name.strip()):
        raise RuntimeFault(f"Your name must be 1 to {MAX_NAME_LENGTH} letters, digits, spaces or @ _ . -",
                           "disclosure_required")
    return name.strip()


def launch_request(data, portfolio):
    """Validate a portfolio launch and return the app, the goal, the lab container and the name."""
    executor = _executor_name(data)
    app = _find(portfolio["apps"], data.get("app_id"))
    source = _find(portfolio["sources"], app["source"]) if app else None
    if app is None or source is None:
        raise RuntimeFault("Pick an application from the portfolio.", "invalid_request")
    if not source.get("enabled") or not app.get("scannable"):
        raise RuntimeFault(f"{app['name']} cannot be assessed yet.", "app_unavailable")
    # an oc_tunnel app has no container: its app id is the target ref (oc_app.endpoint maps it to oc-<app>.test)
    target = app["id"] if app.get("mode") == oc_app.MODE else app.get("lab_container")
    return app, GOAL_TEMPLATE.format(name=app["name"]), target, executor


def candidate_routes(app_id, path=PORTFOLIO_FILE, limit=12):
    """Candidate paths this app exposes (recon/knowledge hint in config), each {path, note?}: the
    agent MAY name one as a scan `route`; the note flags a 2xx control. A string also works."""
    try:
        app = _find(load(path)["apps"], app_id)
    except RuntimeFault:
        app = None
    out = []
    for r in (app or {}).get("scan_candidate_routes") or []:
        route = r if isinstance(r, str) else r.get("path") if isinstance(r, dict) else None
        if isinstance(route, str) and route.startswith("/") and len(route) <= 200:
            note = str(r.get("note") or "")[:80] if isinstance(r, dict) else ""
            out.append({"path": route, "note": note} if note else {"path": route})
    return out[:limit]


def scan_profile(app_id, path=PORTFOLIO_FILE):
    """(placeholder, data_class) for a scan of this app: a lab scan uses a placeholder approval."""
    try:
        app = _find(load(path)["apps"], app_id)
    except RuntimeFault:
        app = None
    if app is None or not app.get("scannable"):
        return DEFAULT_PROFILE
    return app["mode"] == "lab", app["data_class"]
