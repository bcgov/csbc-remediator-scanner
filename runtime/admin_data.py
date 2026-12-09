"""Read-only data for the admin web: each layer's files with their accepted state, and the
pre-approvals file. It reads and hashes files; it never writes."""

import hashlib
import json
import time
from pathlib import Path

from tools import layer_proxy
from .health import LAYER_TITLES, PREAPPROVALS
from .store_preapproval import entry_status, expires_at

ROOT = layer_proxy.ROOT
DOOR_LAYERS = ("identity", "workflow", "knowledge", "capabilities", "governance")  # the layer door covers these
ACCEPTED, CHANGED, NOT_ACCEPTED, NOT_COVERED, MISSING = "accepted", "changed", "not_accepted", "not_covered", "missing"
STAGE_CONTEXTS = "pipeline/*/CONTEXT.md"
APP_KNOWLEDGE = "knowledge/apps/**/*.md"
APP_CONTEXT_DATA = ("knowledge/apps/*/context/**/*.tsv", "knowledge/apps/*/context/**/*.json")
MAX_APP_FILES = 200
IMAGE_RECORDS = "knowledge/decisions/toolbox-image-*.md"
TOOL_NOTES = "knowledge/tools/*.md"
DECLARED_FILES = {
    "identity": [("identity/AGENTS.md", "purpose and behavior of the agent"), ("identity/MANIFESTO.md", "principles")],
    "workflow": [("CONTEXT.md", "project context for every stage")],
    "knowledge": [("knowledge/index.md", "index of app facts"), ("knowledge/research-notes.md", "research notes")],
    "capabilities": [("config/tools.json", "tool catalog and image digests"),
                     ("config/portfolio.json", "apps and sources on the launch screen")],
    "governance": [("governance/rules.md", "limits and change control"), ("governance/change-log.md", "who changed what"),
                   ("governance/learning-policy.md", "what may be learned"),
                   ("governance/preapprovals.json", "pre-approvals")],
}


def _accepted_entries():
    try:
        return json.loads(layer_proxy.MANIFEST.read_text(encoding="utf-8"))["layers"]
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def _state(layer, path, accepted):
    file = ROOT / path
    if not file.is_file():
        return MISSING, None
    if layer not in DOOR_LAYERS:
        return NOT_COVERED, None
    entry = next((e for e in accepted.get(layer, []) if e.get("path") == path), None)
    if entry is None:
        return NOT_ACCEPTED, None
    same = hashlib.sha256(file.read_bytes()).hexdigest() == entry.get("sha256")
    return (ACCEPTED if same else CHANGED), entry


def layer_files(layer):
    """(path, note) for every file this layer lists: the declared ones and, for workflow, each stage contract."""
    files = list(DECLARED_FILES[layer])
    if layer == "workflow":
        files += [(str(p.relative_to(ROOT)), "stage contract") for p in sorted(ROOT.glob(STAGE_CONTEXTS))]
    if layer == "knowledge":
        found = {p for pattern in (APP_KNOWLEDGE, *APP_CONTEXT_DATA) for p in ROOT.glob(pattern) if p.is_file()}
        files += [(str(p.relative_to(ROOT)), "app knowledge") for p in sorted(found)[:MAX_APP_FILES]]
        files += [(str(p.relative_to(ROOT)), "tool note") for p in sorted(ROOT.glob(TOOL_NOTES))]
    if layer == "capabilities":
        files += [(str(p.relative_to(ROOT)), "toolbox image record") for p in sorted(ROOT.glob(IMAGE_RECORDS))]
    return files


def layers_report():
    accepted, report = _accepted_entries(), []
    for layer, title in LAYER_TITLES.items():
        rows = []
        for path, note in layer_files(layer):
            state, entry = _state(layer, path, accepted)
            rows.append({"path": path, "note": note, "state": state,
                         "accepted_by": entry and entry.get("accepted_by"), "accepted_at": entry and entry.get("accepted_at")})
        report.append({"id": layer, "title": title, "files": rows})
    return {"layers": report}


def preapprovals_report(path=PREAPPROVALS, now=None):
    now = time.time() if now is None else now
    try:
        entries = json.loads(Path(path).read_text(encoding="utf-8"))["preapprovals"]
    except OSError:
        return {"file_present": False, "entries": []}
    except (ValueError, KeyError, TypeError):
        return {"file_present": True, "entries": []}
    rows = []
    for entry in entries if isinstance(entries, list) else []:
        if not isinstance(entry, dict):
            continue
        end = expires_at(entry)
        rows.append({"id": entry.get("id"), "tool": entry.get("tool"), "approver": entry.get("approver"),
                     "issued_at": entry.get("issued_at"), "valid_days": entry.get("valid_days"),
                     "expires_at": end.isoformat() if end else None, "status": entry_status(entry, now)})
    return {"file_present": True, "entries": rows}
