"""References per finding from the local RAG DB (offline): WSTG test id, ASVS section, CWE, Cheat Sheet
section. Every line is a lookup result or says 'not found'; nothing is invented."""
import re

import rag_query

WSTG = {"01": "INFO", "02": "CONF", "03": "IDNT", "04": "ATHN", "05": "ATHZ", "06": "SESS", "07": "INPV",
        "08": "ERRH", "09": "CRYP", "10": "BUSL", "11": "CLNT", "12": "APIT"}


def _rank(text, source, ok=lambda r: True):
    """Hits whose path names the finding's words first (stable, so the BM25 order breaks ties)."""
    words = {w for w in re.findall(r"[a-z0-9]{3,}", text.lower())}
    hits = [r for r in rag_query.query(text, 12, source, width=0) if ok(r)]
    return sorted(hits, key=lambda r: -len(words & set(re.findall(r"[a-z0-9]{3,}", r["path"].lower()))))


def _top(text, source, ok=lambda r: True):
    return next(iter(_rank(text, source, ok)), None)


def _wstg(r):
    m = re.search(r"/(\d\d)-[^/]+/(\d\d)-([^/]+)\.md$", r["path"])
    if not m or m.group(1) not in WSTG:
        return None
    return f"WSTG-{WSTG[m.group(1)]}-{m.group(2)} ({m.group(3).replace('_', ' ')})"


def _sheet(r):
    name = r["path"].rsplit("/", 1)[-1].removesuffix(".md").replace("_", " ")
    return f"{name}, section \"{r['heading']}\""


CURATED = {  # T-310, director OK 2026-12-08: reviewed CWE -> (WSTG v4.2 test, ASVS 5.0 section, Cheat Sheet)
    1021: ("WSTG-CLNT-09 (Testing for Clickjacking)", "V3.4 Browser Security Mechanism Headers",
           ("Clickjacking_Defense_Cheat_Sheet", "Defending with X-Frame-Options Response Headers")),
    693: (None, "V3.4 Browser Security Mechanism Headers", ("Content_Security_Policy_Cheat_Sheet", "1. Content-Security-Policy Header")),
    1395: (None, "V15.2 Security Architecture and Dependencies", ("Vulnerable_Dependency_Management_Cheat_Sheet", "Remediation and maintained backports")),
    497: ("WSTG-INFO-05 (Review Webpage Content for Information Leakage)",
          "V13.4 Unintended Information Leakage", None),
}


def _curated(cwe):
    """Reviewed references for a known CWE; the sheet section is shown only if the local corpus has it."""
    wstg, asvs, pick = CURATED[cwe]
    sheet = pick and _top(pick[1], "CheatSheetSeries",
                          lambda r: f"/{pick[0]}.md" in r["path"] and r["heading"] == pick[1])
    return wstg, asvs, sheet


def lines(cls, ref, cwe):
    """Markdown bullet lines for a finding; empty parts are reported as not found."""
    key = int(m.group()) if (m := re.search(r"\d+", str(cwe or ""))) else None
    if key in CURATED:
        wstg, asvs, sheet = _curated(key)
        label = "WSTG"
    else:
        q = f"{cls} {ref}"
        wstg = next((x for x in map(_wstg, _rank(q, "wstg")) if x), None)
        asvs = _top(q, "ASVS", lambda r: "/en/" in r["path"] and re.match(r"V\d+\.\d+ ", r["heading"]))
        asvs = asvs and asvs["heading"]
        sheet = _top(q, "CheatSheetSeries", lambda r: "Cheat_Sheet.md" in r["path"] and r["heading"] != "References")
        label = "WSTG (closest match)"
    return [f"- {label}: {wstg or 'not found'}",
            f"- ASVS: {asvs or 'not found'}",
            f"- CWE: {('CWE-' + str(cwe)) if cwe else 'not recorded'}",
            f"- Cheat Sheet: {_sheet(sheet) if sheet else 'not found'}"]


def block(v):
    """References block for a verification; the remediation cites the Cheat Sheet when one was found."""
    out = lines(v["cls"], v["ref"], v.get("cwe"))
    sheet = out[-1].split(": ", 1)[1]
    cite = f"Remediation source: OWASP {sheet}." if sheet != "not found" else "Remediation source: not found in the local corpus."
    return ["References:", "", *out, "", cite, ""]
