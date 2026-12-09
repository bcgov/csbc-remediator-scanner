"""The 99 DEV tab's one-click "Authorize all", so the owner does not go page to page.

With a typed name and a ticked confirmation it pre-approves every tool for every scannable
application that has no active pre-approval for it. It uses the same writers, the same scope builders
and the same audit log as the Admin web; anything it cannot do (for example the lab container is
down) is listed as skipped, never forced. Layer files are never accepted here:
a person accepts them one by one in the Admin web."""

import threading
import time

from . import admin_authorize_custom, admin_preapprovals, admin_write, portfolio
from .contracts import RuntimeFault
from .health import PREAPPROVALS
from .method_catalog import scan_modes
from .scan_active import allowed as active_allowed
from .capability_scan_tools import LOCAL_TOOLS, WEB_TOOLS
from .scan_modes import tools_of
from .store_preapproval import find_match

TOOL_MODES = WEB_TOOLS + LOCAL_TOOLS

DEFAULT_VALID_DAYS = 7
AUTHORIZE_LOCK = threading.Lock()  # a double click runs one Authorize all at a time
ACTIVE_MODE_SKIP = {"zap_full_active": "active scan is not enabled for this app (active_scan)"}
ITEM_FAULTS = (RuntimeFault, OSError, KeyError, ValueError)  # one bad item never loses the others


def modes_of(tool):
    if tool == "scan_tool":
        return [name for name, mode in scan_modes().items() if mode["tool"] in TOOL_MODES]
    kind = admin_preapprovals.MODE_TOOLS[tool]
    return [name for name, mode in scan_modes().items() if mode["tool"] in tools_of(kind)]


def _preapprove(base, path, now):
    created, skipped = [], []
    for app in (a for a in portfolio.load()["apps"] if a.get("scannable")):
        for tool, mode in ((t, m) for t in admin_preapprovals.ALLOWED_TOOLS for m in ((*modes_of(t),) if t == "scan_tool" else (None, *modes_of(t)))):
            label = f"{tool}/{mode}" if mode else tool
            if mode in ACTIVE_MODE_SKIP and not active_allowed(app["id"]):
                skipped.append(f"{label} for {app['id']}: {ACTIVE_MODE_SKIP[mode]}")
                continue
            try:
                if find_match(tool, admin_preapprovals.scope_for(tool, app, mode), now, path):
                    continue
                request = {**base, "tool": tool, "app_id": app["id"], "valid_days": DEFAULT_VALID_DAYS, "mode": mode}
                created.append(admin_preapprovals.create(request, path)["id"])
            except ITEM_FAULTS as error:
                skipped.append(f"{label} for {app['id']}: {error}")
    more, more_skipped = admin_authorize_custom.grant_custom_paths(base, path, now, DEFAULT_VALID_DAYS, ITEM_FAULTS)
    return created + more, skipped + more_skipped


def authorize_all(data, path=PREAPPROVALS, now=None):
    name = admin_write.actor(data)  # a typed name and a ticked confirmation, or nothing happens
    base = {"name": name, "confirm": True}
    with AUTHORIZE_LOCK:
        created, skipped = _preapprove(base, path, time.time() if now is None else now)
        summary = {"preapprovals_created": created, "skipped": skipped}
        admin_write.audit("authorize_all", name, summary)
    return summary
