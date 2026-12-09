"""Parsers for source and dependency scanners: semgrep, trivy, osv-scanner, gitleaks.

Same record shape as the ZAP parser; every signal has a `location` (file:line or
package) and an `evidence_sha`. Gitleaks keeps path, line and rule only.
"""

from __future__ import annotations

import hashlib
import json
import re

from .errors import ParserError, clean_text

SEVERITY = {"critical": "high", "high": "high", "error": "high", "warning": "medium",
            "medium": "medium", "moderate": "medium", "low": "low", "info": "info"}
_CVE = re.compile(r"^CVE-[0-9]{4}-[0-9]{4,7}$")
MAX_SIGNALS = 500


def load(data, max_bytes):
    if len(data) > max_bytes:
        raise ParserError("input is too large")
    try:
        return json.loads(data)
    except (ValueError, RecursionError):
        raise ParserError("malformed or truncated JSON") from None


def cwe_number(value):
    match = re.search(r"CWE-([0-9]{1,5})", json.dumps(value))
    return int(match.group(1)) if match else None


def signal(kind, name, severity, location, raw, cwe=None, cves=()):
    sha = hashlib.sha256(json.dumps(raw, sort_keys=True, default=str).encode()).hexdigest()
    return {"classification": "candidate_signal", "kind": kind,
            "name": clean_text(str(name), 200)[0], "tool_severity": SEVERITY.get(str(severity).lower(), "unknown"),
            "tool_confidence": "medium", "cwe": cwe, "cve_ids": [c for c in cves if _CVE.fullmatch(c)][:10],
            "location": clean_text(str(location), 300)[0], "evidence_sha": sha}


def record(parser_id, data, signals):
    return {"parser_id": parser_id, "schema": 1, "untrusted": True, "assets": [], "services": [],
            "signals": signals[:MAX_SIGNALS], "counts": {"signals": min(len(signals), MAX_SIGNALS)},
            "truncated": len(signals) > MAX_SIGNALS, "input_bytes": len(data)}


def _items(doc, key):
    items = doc.get(key) if isinstance(doc, dict) else None
    if not isinstance(items, list) or not all(isinstance(i, dict) for i in items):
        raise ParserError(f"no {key} list")
    return items


def parse_semgrep_json(data, max_bytes=8_388_608):
    out = []
    for r in _items(load(data, max_bytes), "results"):
        extra = r.get("extra") or {}
        loc = f"{r.get('path')}:{(r.get('start') or {}).get('line')}"
        out.append(signal("sast", r.get("check_id"), extra.get("severity"), loc, r,
                          cwe_number((extra.get("metadata") or {}).get("cwe"))))
    return record("parser.semgrep_json.v1", data, out)


def parse_trivy_json(data, max_bytes=8_388_608):
    out = []
    for res in _items(load(data, max_bytes), "Results"):
        for v in res.get("Vulnerabilities") or []:
            loc = f"{res.get('Target')}:{v.get('PkgName')}@{v.get('InstalledVersion')}"
            out.append(signal("dependency_cve", v.get("Title") or v.get("VulnerabilityID"),
                              v.get("Severity"), loc, v, cwe_number(v.get("CweIDs")), [str(v.get("VulnerabilityID"))]))
    return record("parser.trivy_json.v1", data, out)


def parse_osv_json(data, max_bytes=4_194_304):
    out = []
    for res in _items(load(data, max_bytes), "results"):
        path = (res.get("source") or {}).get("path")
        for pkg in res.get("packages") or []:
            name = (pkg.get("package") or {}).get("name")
            for v in pkg.get("vulnerabilities") or []:
                ids = [v.get("id")] + list(v.get("aliases") or [])
                sev = (v.get("database_specific") or {}).get("severity")
                out.append(signal("dependency_cve", v.get("summary") or v.get("id"), sev or "medium",
                                  f"{path}:{name}", v, None, [str(i) for i in ids]))
    return record("parser.osv_json.v1", data, out)


def parse_gitleaks_json(data, max_bytes=2_097_152):
    doc = load(data, max_bytes)
    if not isinstance(doc, list) or not all(isinstance(i, dict) for i in doc):
        raise ParserError("no findings list")
    out = [signal("secret", f"secret: {f.get('RuleID')}", "high",
                  f"{f.get('File')}:{f.get('StartLine')}", {k: f.get(k) for k in ("RuleID", "File", "StartLine")}, 798)
           for f in doc]
    return record("parser.gitleaks_json.v1", data, out)
