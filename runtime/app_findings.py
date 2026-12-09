"""Known findings of an app (and of its same_app_as twin), read through the layer door, plus OpenCVE lookups.

Only a short summary leaves this module; every failure is returned as text, never raised."""

import re
import urllib.request

from tools import layer_proxy
from . import app_context, app_knowledge, rag_context
from .app_context import APP_ID, CVE_ID

MAX_FILES = 8
MAX_CVES = 3
MAX_BYTES = 64 * 1024
TIMEOUT_SECONDS = 5
OPENCVE_URL = "https://app.opencve.io/cve/"


def _files(app_id):
    base = layer_proxy.ROOT / "knowledge" / "apps"
    ids = dict.fromkeys(a for a in (app_id, app_knowledge.of(app_id)) if isinstance(a, str) and APP_ID.fullmatch(a))
    return [p for a in ids for p in sorted((base / a / "discovered").glob("*.md"))[:MAX_FILES]]


def known(app_id):
    """(summary, cve ids): one line per knowledge/apps/<app>/discovered file, each read via the door."""
    lines, cves = [], []
    for path in _files(app_id):
        rel = path.relative_to(layer_proxy.ROOT).as_posix()
        verdict = layer_proxy.check("knowledge", rel)["verdict"]
        if verdict != "allow":
            lines.append(f"{rel} {verdict} (not read)")
            continue
        text = path.read_text(encoding="utf-8", errors="replace")[:MAX_BYTES]
        cves += [c for c in CVE_ID.findall(text) if c not in cves]
        lines.append(f"{rel} allow: {text.splitlines()[0].lstrip('# ')[:120] if text else ''}")
    return ("Known findings, re-check them: " + "; ".join(lines) + "." if lines else "No known findings for this app."), cves[:MAX_CVES]


def opencve(cve):
    """A one-line OpenCVE summary of a CVE id, or the failure."""
    if not CVE_ID.fullmatch(cve):
        return f"OpenCVE {cve}: invalid id"
    try:
        with urllib.request.urlopen(OPENCVE_URL + cve, timeout=TIMEOUT_SECONDS) as page:
            html = page.read(MAX_BYTES).decode("utf-8", "replace")
        title = re.search(r"<title>(.*?)</title>", html, re.S)
        return f"OpenCVE {OPENCVE_URL}{cve}: {' '.join(title.group(1).split())[:160] if title else 'no title'}"
    except (OSError, ValueError) as error:
        return f"OpenCVE {OPENCVE_URL}{cve}: lookup failed ({type(error).__name__})"


def attach(store, task, first_round):
    """The task with `known_findings` for the planner; on the first round also record summary + OpenCVE in layer_reads."""
    summary, cves = known(task.get("app"))
    context, read, context_cves = app_context.summary(task.get("app"))
    if first_round:
        store.record_layer_reads(task["id"], " ".join([summary] + [opencve(c) for c in cves]))
        if read:
            store.record_layer_reads(task["id"], "App context used: " + read + "".join(" " + opencve(c) for c in context_cves))
    refs, message = rag_context.citations(summary, context)
    if first_round and message:
        store.record_layer_reads(task["id"], message)
    return dict(task, known_findings=summary, deployment_context=(context + " " + refs).strip())
