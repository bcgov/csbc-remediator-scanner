"""Bounded summary of an app's deployment context (knowledge/apps/<app>/context), read through the layer door.

The facts describe the REAL deployment; the scan target stays the lab/OC copy. Every failure is text, never raised."""

import re

from tools import layer_proxy
from . import app_knowledge, context_extract

CVE_ID = re.compile(r"CVE-[0-9]{4}-[0-9]{4,7}")
APP_ID = re.compile(r"[A-Za-z0-9_.-]{1,64}")
CVE_FILE = "deps/vulnerabilities.md"
PER_FILE_CHARS = 900
MAX_CVES = 5
NOTE = "These facts describe the real deployment; the scan target stays the lab/OC copy. Use them to form hypotheses."


def _read(base, name, notes):
    path = base / name
    if not path.is_file():
        return ""
    rel = path.relative_to(layer_proxy.ROOT).as_posix()
    verdict = layer_proxy.check("knowledge", rel)["verdict"]
    if verdict != "allow":
        notes.append(f"{rel} {verdict} (not read)")
        return ""
    notes.append(f"{rel} allow")
    return path.read_text(encoding="utf-8", errors="replace")


def summary(app_id):
    """(prompt text, files read note, CVE ids): '' text when the app has no context folder."""
    app = app_knowledge.of(app_id)
    if not isinstance(app, str) or not APP_ID.fullmatch(app):
        return "", "", []
    base = layer_proxy.ROOT / "knowledge" / "apps" / app / "context"
    notes = []
    context = _read(base, "CONTEXT.md", notes)
    vulns = _read(base, CVE_FILE, notes)
    parts = [context_extract.internet(context), context_extract.code_paths(_read(base, "probes/code-paths.tsv", notes)),
             context_extract.runtimes(context), context_extract.packages(vulns),
             context_extract.threat(_read(base, "threat-model.md", notes))]
    parts = [p[:PER_FILE_CHARS] for p in parts if p]
    cves = list(dict.fromkeys(CVE_ID.findall(vulns)))[:MAX_CVES]
    if not parts and not cves:
        return "", "; ".join(notes), []
    return f"{NOTE}\n" + "\n".join(parts), "; ".join(notes), cves
