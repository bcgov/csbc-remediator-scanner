"""Paths, the dashboard rewrite and the JSON views the local page reads."""

import base64
import hashlib
import html
import os
from pathlib import Path
import re

from . import finding_rating
from .__main__ import parent_map
from tools.task_report_html import STYLE_HASH

ROOT = Path(__file__).resolve().parents[1]
ASSET_PATH = Path(__file__).resolve().parent / "ui_assets" / "index.html"
# The owner's Agent Control Center snapshot (apps/control-center/generate.mjs, hashed CSP).
DASHBOARD_PATH = ROOT / "ops" / "dashboard.html"
FINDINGS_JS = ROOT / "apps" / "control-center" / "live-findings.js"  # fills Findings live
RUNS_JS = ROOT / "apps" / "control-center" / "live-runs.js"  # fills Run history live
PROXY_BINARY = ROOT / "crates" / "proxy-rs" / "target" / "release" / "csbc-recording-proxy"
GATE_BINARY = ROOT / "crates" / "toolbox-rs" / "target" / "release" / "csbc-toolbox-gate"
PROVIDERS_CONFIG = ROOT / "config" / "providers.json"
CSP_META = re.compile(
    rb'(<meta http-equiv="Content-Security-Policy" content=")([^"]*)(")')
APPROVER_LABEL = re.compile(r"[A-Za-z0-9@_. -]{1,64}")
# The mapping in knowledge/decisions/2026-11-12-architecture-presentation-reference.md plus Operations.
LAYERS = (
    ("Identity", "identity"),
    ("Capabilities", "tools"),
    ("Workflow", "pipeline"),
    ("Workflow", "CONTEXT.md"),
    ("Knowledge", "knowledge"),
    ("Governance", "governance"),
    ("Operations", "ops"),
)


def inject_live(body):
    """Rewrite the dashboard bytes in memory so it may load /live.js and the hashed inline
    live-findings script; unchanged if the CSP meta, its script-src or </body> is not found.
    The policy is decoded into real directives (quotes are entities), edited, and encoded again."""
    meta = CSP_META.search(body)
    end = body.rfind(b"</body>")
    if not meta or end < 0:
        return body
    directives = [i.strip() for i in html.unescape(meta.group(2).decode("utf-8")).split(";") if i.strip()]
    if not any(item.startswith("script-src ") for item in directives):
        return body
    inline = FINDINGS_JS.read_bytes() + b"\n" + RUNS_JS.read_bytes()  # one hashed inline script
    sha = "sha256-" + base64.b64encode(hashlib.sha256(inline).digest()).decode("ascii")
    directives = [item + " 'self'" + (f" '{sha}'" if item.startswith("script-src ") else "")
                  if item.startswith(("script-src ", "connect-src ")) else
                  item + f" '{STYLE_HASH}'" if item.startswith("style-src ") else item
                  for item in directives]  # STYLE_HASH: the report page opened as a blob inherits this CSP
    for name in ("frame-src", "connect-src"):  # frame: the Archify diagram iframe
        if not any(item.startswith(name + " ") for item in directives):
            directives.append(name + " 'self'")
    policy = "; ".join(directives).replace("'", "&#39;").encode("utf-8")
    body = body[:meta.start(2)] + policy + body[meta.end(2):]
    end = body.rfind(b"</body>")  # the policy edit moved it
    tag = b'<script src="/live.js?v=' + _live_version() + b'"></script><script>' + inline + b"</script>"
    return body[:end] + tag + body[end:]


def _live_version():
    """A short tag that changes with the live bundle, so a refresh loads the latest /live.js."""
    from .live_bundle import read_bundle
    try:
        return hashlib.sha1(read_bundle()).hexdigest()[:12].encode("ascii")
    except OSError:
        return b"0"


def layers_payload():
    return [{"layer": layer, "path": path, "exists": os.path.exists(ROOT / path)}
            for layer, path in LAYERS]


def flat_graph(exploration):
    """A flat {id, kind, label, state, parent} list; the id lets the client match "parent"."""
    parent = parent_map(exploration)
    return [{"id": node["id"], "kind": node["kind"], "label": node["label"],
             "state": node["state"], "parent": parent.get(node["id"])}
            for node in exploration["nodes"]]


def graph_extras(graph):
    """Allowlisted dual-graph view: asset graph, all exploration edges and anchors.
    No evidence bodies or claims; "findings" is only label, verdict and summary."""
    def edge(row):
        return {"source": row["source"], "target": row["target"], "relation": row["relation"]}
    return {
        "assets": {"nodes": [{"id": a["id"], "key": a["asset_key"], "kind": a["kind"],
                              "label": a["label"]} for a in graph["assets"]["nodes"]],
                   "edges": [edge(e) for e in graph["assets"]["edges"]]},
        "edges": [edge(e) for e in graph["exploration"]["edges"]],
        "anchors": [{"node_id": a["node_id"], "asset_id": a["asset_id"]}
                    for a in graph["anchors"]],
        "findings": finding_rating.findings(graph["exploration"]["nodes"]),
    }
