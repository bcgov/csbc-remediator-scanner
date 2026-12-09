"""Creating and revoking pre-approvals from the admin web. The scope comes from the same builder the
engine uses for a real scan, so what is pre-approved is exactly what will be asked. A broken
file is never overwritten: it is refused, so a person can look at it first."""

import json
from datetime import datetime, timezone
from pathlib import Path

from . import capabilities, oc_app, portfolio
from .admin_write import WRITE_LOCK, actor, audit, write_json_atomic
from .contracts import RuntimeFault
from .custom_path_scope import CUSTOM_TOOL, scope_for_custom_path
from .health import PREAPPROVALS
from .capability_scan_tools import tool_of
from .scan_modes import mode_values
from .store_preapproval import ALLOWED_VALID_DAYS, stable_scope

ALLOWED_TOOLS = ("scan_nmap", "scan_zap", "scan_tool")  # what Authorize all may grant in one click
MODE_TOOLS = {"scan_nmap": "nmap_connect_scan", "scan_zap": "zap_baseline"}  # capability tool -> catalog mode tool
CLICK_ONLY_TOOLS = (CUSTOM_TOOL,)  # custom_path is part of Authorize all; this tuple lists the tool that may also be granted alone by its own typed name and click
TEMPLATE_TASK_ID = "preapproval"  # a stand-in task: its run id is dropped from the stored scope


def _load(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"preapprovals": []}
    except (OSError, ValueError):
        raise RuntimeFault("The pre-approvals file is unreadable; fix it by hand first.", "preapprovals_invalid") from None


def _entries(document):
    if not isinstance(document, dict) or not isinstance(document.get("preapprovals"), list):
        raise RuntimeFault("The pre-approvals file has an unexpected shape; fix it by hand first.", "preapprovals_invalid")
    return document["preapprovals"]


def scope_for(tool, app, mode=None):
    if tool == CUSTOM_TOOL:
        return scope_for_custom_path(app)
    task = {"id": TEMPLATE_TASK_ID, "app": app["id"], "target": {"lab_container": app["id"] if app.get("mode") == oc_app.MODE else app["lab_container"]}}
    if mode:
        task["mode"] = mode
    return stable_scope(capabilities.approval_scope(tool, task))


def create(data, path=PREAPPROVALS, audit_log=None):
    name, tool, days = actor(data), data.get("tool"), data.get("valid_days")
    mode = data.get("mode")
    app = next((a for a in portfolio.load()["apps"] if a["id"] == data.get("app_id") and a.get("scannable")), None)
    if tool not in ALLOWED_TOOLS + CLICK_ONLY_TOOLS or app is None or isinstance(days, bool) or days not in ALLOWED_VALID_DAYS:
        raise RuntimeFault("Pick a tool, a scannable application and 7 or 14 days.", "invalid_request")
    if mode:
        mode_values(tool_of(mode) if tool == "scan_tool" else MODE_TOOLS[tool], mode)  # refuses a mode not in the catalog or of another tool
    issued = datetime.now(timezone.utc).replace(microsecond=0)
    tag = f"-{mode}" if mode else ""
    entry = {"id": f"pa-{tool}-{app['id']}{tag}-{issued:%Y%m%d%H%M%S}", "tool": tool, "scope": scope_for(tool, app, mode),
             "approver": name, "issued_at": issued.isoformat(), "valid_days": days}
    with WRITE_LOCK:
        document = _load(path)
        entries = _entries(document)
        if any(isinstance(e, dict) and e.get("id") == entry["id"] for e in entries):
            raise RuntimeFault("Wait a second and try again: that pre-approval id already exists.", "conflict")
        entries.append(entry)
        write_json_atomic(path, document)
        audit("create_preapproval", name, {"id": entry["id"], "tool": tool, "app": app["id"], "mode": mode, "valid_days": days},
              *([audit_log] if audit_log else []))
    return {"id": entry["id"]}


def revoke(data, path=PREAPPROVALS, audit_log=None):
    name, entry_id = actor(data), data.get("id")
    with WRITE_LOCK:
        document = _load(path)
        found = next((e for e in _entries(document) if isinstance(e, dict) and e.get("id") == entry_id), None)
        if found is None:
            raise RuntimeFault("That pre-approval does not exist.", "not_found")
        found.update(revoked=True, revoked_by=name, revoked_at=datetime.now(timezone.utc).replace(microsecond=0).isoformat())
        write_json_atomic(path, document)
        audit("revoke_preapproval", name, {"id": entry_id}, *([audit_log] if audit_log else []))
    return {"id": entry_id}
