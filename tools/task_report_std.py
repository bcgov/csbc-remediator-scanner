"""Industry-standard references for a finding: CWE -> CVE -> CVSS -> KEV.
CWE comes from the scanner record (ZAP cweid) or the agent tag "cwe". CVSS v3.1: the agent proposes a
base vector in the tag "cvss"; the score and rating are computed by the `cvss` library, never taken
from the agent. CVE and KEV are not looked up yet (phase 2), so the report says so plainly."""
import re

try:
    from cvss import CVSS3
except ImportError:  # the report still renders; CVSS then shows "not scored"
    CVSS3 = None

NO_CVE = "CVE: none identified"
NO_KEV = "KEV: not applicable (no CVE)"


def cvss(vector):
    """{"vector", "score", "rating"} for a valid CVSS v3.x base vector, else None."""
    if CVSS3 is None or not isinstance(vector, str) or not 0 < len(vector.strip()) <= 200:
        return None
    text = vector.strip()
    try:
        c = CVSS3(text if text.upper().startswith("CVSS:3") else "CVSS:3.1/" + text)
        return {"vector": c.clean_vector(), "score": float(c.scores()[0]), "rating": c.severities()[0]}
    except Exception:  # an invalid vector is not scored; it never stops the report
        return None


def cwe(value):
    """The CWE number (1 to 99999) from 693, "693" or "CWE-693", else None."""
    m = re.fullmatch(r"(?:CWE-)?(\d{1,5})", str(value).strip(), re.I) if value not in (None, "") else None
    n = int(m.group(1)) if m else 0
    return n if 0 < n <= 99999 else None


def scanner_cwes(evidence):
    """{signal name: CWE} from the scanner records kept in the evidence rows."""
    out = {}
    for e in evidence:
        records = e["inner"].get("records")
        for s in (records.get("signals") or []) if isinstance(records, dict) else []:
            if isinstance(s, dict) and s.get("name") and cwe(s.get("cwe")):
                out.setdefault(str(s["name"]).strip(" ."), cwe(s["cwe"]))
    return out


def match(text, cmap):
    """The CWE of the scanner signal named text (a recorded name may be shortened)."""
    t = str(text).strip(" .")
    return next((c for n, c in cmap.items() if t and (n.startswith(t) or t.startswith(n))), None)


def chain(row):
    """One line: CWE -> CVE -> CVSS -> KEV."""
    c = f"CWE-{row['cwe']}" if row.get("cwe") else "CWE: not recorded"
    return f"{c} → {NO_CVE} → {cvss_text(row.get('cvss'))} → {NO_KEV}"


def cvss_text(s):
    return f"CVSS {s['score']:.1f} ({s['rating']}) {s['vector']}" if s else "CVSS: not scored"


def severity(row_cvss, fallback):
    """The CVSS qualitative rating when scored, else the existing provisional label."""
    if not row_cvss:
        return fallback
    rating = "Informational" if row_cvss["rating"] == "None" else row_cvss["rating"]  # an all-N vector scores 0.0: not a vulnerability rating
    return f"{rating}, CVSS {row_cvss['score']:.1f}"
