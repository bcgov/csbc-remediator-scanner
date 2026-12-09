"""Turning toolbox output into graph results, and the two scan capabilities."""
import json
from urllib.parse import urlsplit
from .capability_base import LAB_PORT, _host_key_for, _scan_container
from .scan_active import zap_tool
from .capability_scan_scope import _nmap_approval, _pinned_mode, _zap_approval
from .capability_scan_toolbox import _run_toolbox
from . import scan_compact, scan_fact_text, scan_fingerprint, zap_access
from .scan_modes import mode_values


def _scan_result(host_key, extra_key, extra_label, normalized, prefer=None, findings=()):
    records = normalized.get("records") or {}
    signals = records.get("signals") or []
    first_asset = (records.get("assets") or [None])[0]
    host_label = "Scanned lab host"
    if isinstance(first_asset, dict) and isinstance(first_asset.get("state"), str):
        host_label = f"Scanned lab host ({first_asset['state']})"
    verdict = "candidate" if signals else "not_evaluated"
    # A scan has no verdict of its own; show its reason, and a real status only if not the plain
    # "inconclusive" (so an error or blocked state still surfaces). Garage owns the verdict words.
    from .store_constants import WRITEBACK_SUMMARY_MAX  # local import avoids a module-load cycle
    status = normalized.get("status")
    head = "Toolbox run finished" if status in (None, "inconclusive") else f"Toolbox run finished: {status}"
    summary = f"{head} ({normalized.get('reason_code')})."
    paths = []
    for asset in records.get("assets") or []:
        if isinstance(asset, dict) and asset.get("kind") == "route" and isinstance(asset.get("uri"), str):
            path = urlsplit(asset["uri"]).path
            if path and path not in paths:
                paths.append(path)
    # Keep the exact path the agent pointed this scan at (when the scan really observed it) at the
    # front, so a deeper route the agent chose is recorded in seen_routes and not truncated away.
    if prefer and prefer in paths:
        paths = [prefer] + [p for p in paths if p != prefer]
    names = scan_fact_text.signal_names(signals)
    if svc := scan_fact_text.services(records):
        summary += " Services: " + ", ".join(svc) + "."
    if paths:
        summary += " Routes: " + ", ".join(paths[:6])
    if names:
        summary += " Signals: " + "; ".join(names)
    from .contracts import encode_json
    from .store_constants import WRITEBACK_MAX_BYTES
    if findings:
        normalized = dict(normalized, fingerprint=list(findings))
        summary = "x" * (scan_fingerprint.FACT_MAX + 16) + summary  # room annotate() adds, so the final size still fits
    result = {
        "phase": "scan", "summary": summary[:WRITEBACK_SUMMARY_MAX], "verdict": verdict,
        "assets": [
            {"key": host_key, "kind": "host", "label": host_label},
            {"key": extra_key, "kind": "service", "label": extra_label},
        ],
    }
    # The evidence is a JSON string inside the write-back body, so it is escaped a second time:
    # budget against the fully serialized body, not the inner JSON.
    room = "x" * (scan_fingerprint.FACT_MAX + 16 if findings else 0)  # the summary prefix annotate() adds
    fits = lambda text: len(encode_json(dict(result, summary=result["summary"] + room, evidence=text)).encode()) <= WRITEBACK_MAX_BYTES
    # The normalized record is already redacted (no address) and bounded by the toolbox parser.
    result["evidence"] = json.dumps(scan_compact.compact(normalized, fits), ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    return result


def _scan(capability_id, toolbox_tool_id, task, approval_builder, extra_args, key_suffix, label_for):
    """Shared toolbox-scan path for both tools. The lab container is resolved once and reused for
    both the approval and the toolbox invocation. approval_builder, extra_args, key_suffix and
    label_for carry the few real per-tool differences (zap's spider timeout, the extra anchored
    asset's key, and how each tool's result becomes a label)."""
    lab_container = _scan_container(task)
    normalized = _run_toolbox(toolbox_tool_id, task, lab_container,
                               approval_builder(task, lab_container), extra_args)
    host_key = _host_key_for(capability_id, task)
    findings = scan_fingerprint.findings_for(task)
    result = _scan_result(host_key, f"{host_key}:{key_suffix}", label_for(normalized), normalized,
                          ((task.get("approval") or {}).get("scope") or {}).get("route"), findings)
    return scan_fingerprint.annotate(result, task, findings)


def _scan_asset_keys(capability_id, key_suffix):
    """The two asset keys a scan capability will anchor, known before it runs."""
    def asset_keys(task):
        host_key = _host_key_for(capability_id, task)
        return (host_key, f"{host_key}:{key_suffix}")
    return asset_keys


def _nmap_label(normalized):
    services = (normalized.get("records") or {}).get("services") or []
    if services and isinstance(services[0], dict) and services[0].get("service"):
        return f"{services[0]['service']} on port {LAB_PORT}"
    if services and isinstance(services[0], dict):
        return f"port {LAB_PORT} ({services[0].get('state', 'unknown')})"
    return f"port {LAB_PORT} (no result)"


def _zap_label(normalized):
    routes = ((normalized.get("records") or {}).get("counts") or {}).get("routes", 0)
    return (f"{routes} observed route(s) on the approved path" if routes
            else "approved path (no route observed)")


def _nmap_execute(task):
    return _scan("scan_nmap", "nmap_connect_scan", task, _nmap_approval, (), str(LAB_PORT), _nmap_label)


def _zap_execute(task):
    tool = zap_tool(_pinned_mode(task))
    spider = mode_values(tool, _pinned_mode(task))["spider_minutes"]
    return _scan("scan_zap", tool, task, _zap_approval,
                 ("--set", f"spider_minutes={spider}", *zap_access.seed_args(task, tool)), "route", _zap_label)
