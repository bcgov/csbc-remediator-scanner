"""Risk-based fix priority (OWASP): KEV -> EPSS -> CVSS -> remediation effort. Offline: reads the dated
local copy written by bin/projects/csbc_fetch_kev_epss.sh. A finding without CVE says so, never empty."""
import json
import os

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ops", "runtime", "threat-data")
EPSS_HIGH = 0.1
# Fix effort per finding type (substring of the class/slug). Edit here; unknown types default to medium.
EFFORT = {"missing-": "low", "header": "low", "version-disclosure": "low", "banner": "low",
          "cookie": "low", "cors": "medium", "csrf": "medium", "injection": "medium", "auth": "medium"}


def effort_of(cls):
    return next((e for k, e in EFFORT.items() if k in str(cls or "").lower()), "medium")


def _load(name):
    try:
        with open(os.path.join(DATA, name), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _rating(score):
    return "Critical" if score >= 9 else "High" if score >= 7 else "Medium" if score >= 4 else "Low"


OPENCVE_URL = "https://app.opencve.io/cve/"  # public page, no token


def assess(cwe=None, cve=None, cvss=None, rating=None, effort=None, cls=None, data=None):
    """{"priority": "P1".."P4", "why": one line}. cvss is the base score (float) or None."""
    kev, epss = data if data else (_load("kev.json"), _load("epss.json"))
    effort = effort or effort_of(cls)
    in_kev = bool(cve) and any(v.get("cveID") == cve for v in (kev or {}).get("vulnerabilities", []))
    score = next((float(r["epss"]) for r in (epss or {}).get("data", []) if r.get("cve") == cve), None)
    if not cve:
        kev_t, epss_t = "not in KEV", "EPSS n/a (no CVE)"
    else:
        kev_t = "in KEV (actively exploited)" if in_kev else ("not in KEV" if kev else "KEV n/a (no local copy)")
        epss_t = f"EPSS {score:.2f}" if score is not None else "EPSS n/a (no local score)"
    cvss_t = (f"CVSS {cvss} {rating or _rating(cvss)}" if cvss is not None else "CVSS n/a")
    if in_kev:
        pri = "P1"
    elif score is not None and score >= EPSS_HIGH:
        pri = "P1" if score >= 0.5 else "P2"
    else:
        pri = "P4" if cvss is None or cvss < 4 else "P3" if cvss < 7 else "P2"
    tail = {"low": "low effort -> quick win", "medium": "medium effort", "high": "high effort"}.get(effort, "effort n/a")
    ref = f", OpenCVE {OPENCVE_URL}{cve}" if cve else ""
    return {"priority": pri, "why": f"{kev_t}, {epss_t}, {cvss_t}, {tail}{ref}",
            "cve": cve or "no CVE", "cwe": cwe, "effort": effort}
