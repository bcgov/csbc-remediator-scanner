"""The gate ledger: a short DONE / NEXT block for the planner prompt, built only from recorded facts.

DONE mirrors the Engine repeat guard (store_intents.enqueue): a scan is done when a completed intent
of that tool anchored the tool's whole planned asset set, with the same resolved ZAP mode (the guard
reads no mode for nmap, so one completed nmap covers every nmap mode and route). NEXT lists only what
the guard still accepts at this stage. This text only informs the agent; the Engine guard stays the
last check and the agent still decides."""

from . import method_catalog, scan_active as active
from .signal_coverage import _nodes, pending

# Rules as data: the catalog tool each capability runs, and the one line each stage shows.
CAPABILITY = {"nmap_connect_scan": "scan_nmap", "zap_baseline": "scan_zap", "zap_full_active": "scan_zap",
              **dict.fromkeys(("nuclei_templates", "schemathesis_openapi", "trivy_image", "trivy_fs", "semgrep_src",
                               "gitleaks_src", "osv_scanner_src"), "scan_tool")}
MODE_AWARE = {"scan_zap", "scan_tool"}  # the guard compares the resolved mode only for these tools
STAGES = {
    "discover": "No scan has completed yet: dispatch one scan from NEXT.",
    "prove": "Scans done: prefer a verify_candidate from NEXT; a scan only if NEXT still lists one.",
    "scan_more": "No signal waits for a verdict: run a scan from NEXT, or finish if none adds coverage.",
    "finish": "Nothing in NEXT: finish.",
}
MAX_ITEMS = 10  # keeps the block small for the 16K local window


def _mode(app, tool, mode):
    return active.resolve_mode(app, mode) if tool in MODE_AWARE else None


def done(snapshot):
    """{tool: set of resolved modes} of completed scans that anchored the tool's whole planned set."""
    task, graph = snapshot["task"], snapshot["graph"]
    anchored = {}
    for anchor in graph.get("anchors") or ():
        anchored.setdefault(anchor["node_id"], set()).add(anchor["asset_id"])
    result = {}
    for node in _nodes(graph, "intent"):
        tool = node.get("tool")
        planned = frozenset(snapshot["targets"].get(tool) or ())
        if node["state"] == "completed" and tool in snapshot["targets"] and frozenset(anchored.get(node["id"], ())) == planned:
            result.setdefault(tool, set()).add(_mode(task["app"], tool, (node.get("payload") or {}).get("mode")))
    return result


def next_modes(snapshot, finished=None):
    """Catalog scan modes the repeat guard still accepts, as (tool, mode) pairs."""
    finished, app = done(snapshot) if finished is None else finished, snapshot["task"]["app"]
    try:
        catalog = method_catalog.scan_modes()
    except Exception:
        return []
    pairs = []
    for name, entry in sorted(catalog.items()):
        tool = CAPABILITY.get(entry.get("tool"))
        if tool not in snapshot["targets"] or (name == active.ACTIVE_MODE and not active.allowed(app)):
            continue
        if tool in finished and (tool not in MODE_AWARE or _mode(app, tool, name) in finished[tool]):
            continue
        pairs.append((tool, name))
    return pairs


def _label(tool, modes):
    if tool not in MODE_AWARE:
        return tool + " (any mode or route is refused now)"
    return tool + " " + ", ".join(sorted(m or "default" for m in modes))


def text(snapshot):
    """The DONE / NEXT block for a scan task; '' for a fixture task."""
    if not snapshot["task"].get("target"):
        return ""
    finished = done(snapshot)
    scans = next_modes(snapshot, finished)
    signals = pending(snapshot["graph"])[:MAX_ITEMS] if finished else []
    stage = "discover" if not finished else "prove" if signals else "scan_more" if scans else "finish"
    lines = ["Gate ledger (recorded facts; the Engine refuses any DONE step again):",
             "DONE: " + ("; ".join(_label(t, m) for t, m in sorted(finished.items())) or "nothing yet")]
    allowed = [f"{t} mode {m}" for t, m in scans] + (["verify_candidate for: " + "; ".join(signals)] if signals else [])
    lines.append("NEXT allowed: " + (" | ".join(allowed) or "finish"))
    lines.append(STAGES[stage])
    return "\n".join(lines) + "\n"
