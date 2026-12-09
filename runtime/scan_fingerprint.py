"""Cheap deterministic first pass: SBOM fingerprint + CVE match, as facts with remediation, before any LLM."""

import json
from tools.toolbox.fingerprint import fingerprint

FACT_MAX = 600


def findings_for(task):
    """Fingerprint findings for the approved target URL; [] when there is no URL or the probe fails (never raises)."""
    url = str((((task.get("approval") or {}).get("scope") or {}).get("target") or {}).get("url") or "")
    if not url.startswith(("http://", "https://")):
        return []
    try:
        return fingerprint(url, timeout=5).get("findings") or []
    except Exception:
        return []


def fact_text(finding):
    return (f"{finding['cve']} ({finding['severity']}): {finding['product']} {finding['version']}; "
            f"remediation: {finding['remediation']}")


def annotate(result, task, findings=None):
    """Prepend the fingerprint facts to a scan result summary and mark it a candidate when any CVE matched."""
    findings = findings_for(task) if findings is None else findings
    if not findings:
        return result
    facts = " | ".join(fact_text(f) for f in findings)
    out = dict(result, verdict="candidate", summary=f"Fingerprint: {facts[:FACT_MAX]}. {result['summary']}")
    try:
        evidence = json.loads(result["evidence"])
        evidence["fingerprint"] = findings
        out["evidence"] = json.dumps(evidence, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    except (ValueError, TypeError, KeyError):
        pass
    return out
