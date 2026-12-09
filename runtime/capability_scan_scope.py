"""Scopes and toolbox approval documents for the nmap and ZAP scans."""

import os
import tempfile
from datetime import datetime, timedelta, timezone
from . import oc_app, portfolio, scan_active as active, zap_access
from .contracts import RuntimeFault
from .capability_base import APPROVAL_VALID_MINUTES, LAB_HOST, LAB_PORT, _run_id_for
from .scan_modes import mode_values


def _pinned_mode(task, payload=None):
    """The scan mode: pinned in the approved scope if present, else the agent's choice in this
    dispatch (payload), else the one the task names."""
    scope = (task.get("approval") or {}).get("scope")
    if isinstance(scope, dict) and "mode" in scope:
        return scope["mode"]
    return (payload or {}).get("mode") or task.get("mode")


def _pinned_route(task, payload=None):
    """The scan path the agent pointed this scan at: pinned in the approved scope if present,
    else the agent's choice in this dispatch (payload), else the site root. Reading the pinned
    value at run time keeps it identical to the snapshot the human approved."""
    scope = (task.get("approval") or {}).get("scope")
    if isinstance(scope, dict) and scope.get("route"):
        return scope["route"]
    return (payload or {}).get("route") or "/"


def _nmap_scope(task, lab_container, payload=None):
    mode = _pinned_mode(task, payload)
    values = mode_values("nmap_connect_scan", mode)
    host, port, identity = oc_app.endpoint(task, lab_container, LAB_HOST, LAB_PORT, mode)
    scope = {
        "schema_version": 1, "run_id": _run_id_for("scan_nmap", task, mode), "tool": "nmap_connect_scan",
        "target": {"host": host, "ports": oc_app.lab_ports(task, values["ports"], port) or [port]}, "route": "n/a", "method": "n/a",
        "data_class": portfolio.scan_profile(task.get("app"))[1], "identity_ref": "none",
        "limits": {key: values[key] for key in ("max_seconds", "max_rate", "max_output_bytes")},
        "network_class": "private", **identity,
    }
    return dict(scope, mode=mode) if mode else scope


def _zap_scope(task, lab_container, payload=None):
    mode = active.resolve_mode(task.get("app"), _pinned_mode(task, payload))
    tool = active.zap_tool(mode)
    route = zap_access.active_route(task, tool, _pinned_route(task, payload))  # openapi_path app: active scans "/"
    active.refuse_unless_allowed(task.get("app"), mode)
    host, port, identity = oc_app.endpoint(task, lab_container, LAB_HOST, LAB_PORT, mode)
    values = mode_values(tool, mode)
    scope = {
        "schema_version": 1, "run_id": _run_id_for("scan_zap", task, mode), "tool": tool,
        "target": {"url": f"http://{host}:{port}{route}"}, "route": route, "method": "GET",
        "data_class": portfolio.scan_profile(task.get("app"))[1], "identity_ref": "none",
        "limits": {key: values[key] for key in ("max_seconds", "max_requests_total", "max_output_bytes")},
        "network_class": "private", **identity,
        **({"notice": active.NOTICE} if tool == active.ACTIVE_MODE else {}),
    }
    return dict(scope, mode=mode) if mode else scope


def _approval_document(scope, task):
    """The toolbox approval file for one approved scan. It fails closed: with no recorded human
    approval, or a scope that differs from the one approved, nothing runs. `placeholder` comes from
    the app's portfolio mode: true for the synthetic lab (the toolbox uses it as the synthetic-lab
    label), false for an owned_local app, which needs the real approval and data class rules in
    tools/toolbox/egress_owned.py. It is not a bypass, and the approver is the human who decided."""
    approval = task.get("approval")
    if not isinstance(approval, dict) or not approval.get("decided_by"):
        raise RuntimeFault("A human approval is required before this scan.", "approval_required")
    if approval.get("scope") != scope:
        raise RuntimeFault("The approved scope does not match this scan.", "approval_scope_changed")
    stamp = "%Y-%m-%dT%H:%M:%SZ"
    decided = datetime.fromtimestamp(approval["decided_at"], timezone.utc)
    expires = datetime.now(timezone.utc) + timedelta(minutes=APPROVAL_VALID_MINUTES)
    document = {key: value for key, value in scope.items() if key not in ("mode", "notice")}  # shown to the human, not toolbox fields
    document.update({
        "approver": approval["decided_by"], "issued_at": decided.strftime(stamp),
        "expires_at": expires.strftime(stamp), "approvals": ["recon_connectivity_approval"],
        "placeholder": portfolio.scan_profile(task.get("app"))[0],
    })
    return document


def _nmap_approval(task, lab_container):
    return _approval_document(_nmap_scope(task, lab_container), task)


def _zap_approval(task, lab_container):
    return _approval_document(_zap_scope(task, lab_container), task)


def _write_private_approval(data):
    descriptor, path = tempfile.mkstemp(prefix="csbc-toolbox-approval-", suffix=".json")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(data)
        return path
    except BaseException:
        os.unlink(path)
        raise
