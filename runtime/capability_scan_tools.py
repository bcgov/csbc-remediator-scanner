"""scan_tool: the seven catalog tools beyond nmap and ZAP, each picked by its scan mode.

The mode names the tool (nuclei, schemathesis, trivy, semgrep, gitleaks, osv-scanner). Web tools get
a URL scope like ZAP; source and image tools read only the read-only mounts, so their scope names
the app host and no network egress. Same approval, gate and ledger path as scan_zap."""

import hashlib

from tools.toolbox import mounts
from . import oc_app, portfolio, zap_access
from .capability_base import LAB_HOST, LAB_PORT
from .capability_scan_results import _scan
from .capability_scan_scope import _approval_document, _pinned_mode, _pinned_route
from .contracts import RuntimeFault
from .method_catalog import scan_modes
from .scan_modes import mode_values

WEB_TOOLS = ("nuclei_templates", "schemathesis_openapi")
LOCAL_TOOLS = ("trivy_image", "trivy_fs", "semgrep_src", "gitleaks_src", "osv_scanner_src")
LIMIT_KEYS = ("max_seconds", "max_rate", "max_requests_total", "max_output_bytes")


def tool_of(mode):
    entry = scan_modes().get(mode) if isinstance(mode, str) else None
    if entry is None or entry["tool"] not in WEB_TOOLS + LOCAL_TOOLS:
        raise RuntimeFault("This scan mode is not one of the catalog tool modes.", "invalid_agent_decision")
    return entry["tool"]


def _source_ref(task, tool):
    """Source and image scans name the one app whose source_scope the approval covers; others carry none."""
    if tool not in LOCAL_TOOLS:
        return "none"
    app_id = task.get("app")
    try:
        mounts.ro_mounts(tool, f"source:{app_id}")
    except (mounts.SourceScopeError, TypeError):
        raise RuntimeFault("This app has no approved source scope for source or image scans.",
                           "invalid_agent_decision") from None
    return f"source:{app_id}"


def tool_scope(task, lab_container, payload=None):
    mode = _pinned_mode(task, payload)
    tool = tool_of(mode)
    values = mode_values(tool, mode)
    host, port, identity = oc_app.endpoint(task, lab_container, LAB_HOST, LAB_PORT, mode)
    route = _pinned_route(task, payload) if tool in WEB_TOOLS else "n/a"
    if tool == "schemathesis_openapi" and not zap_access._app(task.get("app")).get("openapi_path"):
        raise RuntimeFault("This app has no openapi_path for schemathesis.", "invalid_agent_decision")
    target = {"url": f"http://{host}:{port}{route}"} if tool in WEB_TOOLS else {"host": host, "ports": [port]}
    return {
        "schema_version": 1,  # run id: within the 63-char limit
        "run_id": f"csbc-st-{hashlib.sha1(mode.encode()).hexdigest()[:8]}-{task['id']}", "tool": tool, "target": target,
        "route": route, "method": "GET" if tool in WEB_TOOLS else "n/a",
        "data_class": portfolio.scan_profile(task.get("app"))[1], "identity_ref": _source_ref(task, tool),
        "limits": {key: values[key] for key in LIMIT_KEYS if key in values},
        "network_class": "private", **(identity if tool in WEB_TOOLS else {}), "mode": mode,
    }


def _extra_args(task, tool):
    if tool != "schemathesis_openapi":
        return ()
    scope = (task.get("approval") or {}).get("scope") or {}
    base = str(scope["target"]["url"]).rstrip("/")
    return ("--set", f"openapi_url={base}{zap_access._app(task.get('app'))['openapi_path']}")


def _label(normalized):
    count = ((normalized.get("records") or {}).get("counts") or {}).get("signals", 0)
    return f"{normalized.get('toolrun', {}).get('tool', 'tool')}: {count} signal(s)"


def tool_execute(task):
    scope = (task.get("approval") or {}).get("scope") or {}
    tool = tool_of(scope.get("mode"))

    def approval(task, lab_container):
        return _approval_document(tool_scope(task, lab_container), task)

    args = _extra_args(task, tool)
    return _scan("scan_tool", tool, task, approval, args, "tool", _label)
