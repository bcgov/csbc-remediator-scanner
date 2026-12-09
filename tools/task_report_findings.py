"""Finding files and the linked Findings table. Each CONFIRMED finding gets a canonical card at
knowledge/apps/<app>/discovered/<slug>.md and a copy next to the report, and the report links it,
matching the hand-authored assessment reports. Unverified candidates stay plain text (no file)."""
import os
import re
from collections import Counter

import task_report_std as std

HEAD = ["ID", "Severity assessment", "Standard reference (CWE → CVE → CVSS → KEV)", "Recorded observation",
        "Unproven part"]


def slug_of(cls):
    slug = re.sub(r"[^a-z0-9]+", "-", str(cls).lower()).strip("-")
    return slug or "finding"


def _words(text):
    return re.findall(r"[a-z0-9]+", str(text).lower())


def score(v, text):
    """2: the recipe's acronym (csp, xcto) names this signal; 1: the class words are in it; else 0."""
    words = _words(text)
    init = "".join(w[0] for w in words)
    if any(3 <= len(t) <= 4 and t != "example-service" and (t in words or init.startswith(t)) for t in _words(v["ref"])):
        return 2
    cls = {w for w in _words(v["cls"]) if w not in {"missing", "no", "not", "set", "the", "a"}}
    return int(bool(cls) and cls <= set(words))


def assign(signals, verifs):
    """Verifications per signal: each goes to the signal that scores highest for it (first on ties)."""
    out = [[] for _ in signals]
    for v in verifs:
        scores = [score(v, s) for s in signals]
        if scores and max(scores) > 0:
            out[scores.index(max(scores))].append(v)
    return out


def collapse(verifs, signals):
    """Confirmed verifications of the same issue (class, CWE, location) are one: keep one, list every recipe.
    The recommendation text is not identity: different issues can share generic advice."""
    keep, drop = {}, set()
    for v in sorted(verifs, key=lambda v: -max([score(v, s) for s in signals] or [0])):
        if v["status"] != "confirmed":
            continue
        ident = (v["cls"], v.get("cwe"), v.get("loc"))
        if ident in keep:
            keep[ident]["ref"] += ", " + v["ref"]
            drop.add(id(v))
        else:
            keep[ident] = v
    return [v for v in verifs if id(v) not in drop]


def set_keys(verifs):
    """Card slug per confirmed verification; a class shared by several gets the recipe in its slug."""
    cls = Counter(v["cls"] for v in verifs if v["status"] == "confirmed")
    for v in verifs:
        v["key"] = slug_of(f"{v['cls']}-{v['ref']}" if cls[v["cls"]] > 1 else v["cls"])


def findings_table(rows, cell):
    """The Findings table; a confirmed row's ID is a markdown link to its discovered/<slug>.md."""
    out = ["| " + " | ".join(HEAD) + " |", "|" + "---|" * len(HEAD)]
    for row in rows:
        ident = f"[{row['id']}](discovered/{slug_of(row['slug'])}.md)" if row.get("slug") else row["id"]
        out.append("| " + " | ".join(
            [ident, cell(row["severity"]), cell(std.chain(row)), cell(row["observation"]), cell(row["unproven"])]) + " |")
    return out


def _card(v, app, date, clean):
    rec = v.get("rec") or "No recommendation recorded for this finding."
    return "\n".join([
        f"# {clean(v['cls'])}: {clean(v.get('summary') or v['cls'])}", "",
        "| Field | Value |", "|---|---|",
        f"| App / component | {clean(app)} |",
        f"| First recorded | {clean(date)} |",
        f"| Severity | {clean(std.severity(v.get('cvss'), (v.get('sev') or 'not recorded') + ', provisional'))} |",
        f"| CWE | {('CWE-' + str(v['cwe'])) if v.get('cwe') else 'not recorded'} |",
        f"| CVE | {std.NO_CVE[5:]} |",
        f"| CVSS v3.1 | {clean(std.cvss_text(v.get('cvss')))} |",
        f"| KEV | {std.NO_KEV[5:]} |",
        f"| Evidence method | Garage 2.0 dynamic verification (recipe {clean(v['ref'])}) |",
        "| Assessment | Confirmed: the hypothesis survived the listed refutation attempts |",
        "| Owner acceptance | Pending |", "| Remediation | Not started |", "",
        "## Recorded evidence", "",
        f"Garage 2.0 verdict confirmed. Checks: {clean(v['checks'])}. "
        f"Last control status: {clean(v['control'])}.",
        f"Evidence sha256 {clean(v['sha'])}..., {clean(v['bytes'])} bytes, {v['n']} check(s). "
        "No raw response bodies are stored.", "",
        "## Recommended remediation and recheck", "",
        clean(rec), "",
        "Limitation: confirmed for the route, version and configuration tested on this run; an "
        "absent header is observed, not proven for every route. A named human applies and re-checks.",
        ""])


def write_files(report, out, repo_root, clean):
    """Write one card per confirmed finding to the app knowledge AND next to the report. Best-effort:
    a write problem for one directory never stops the others or the report. Returns the slugs."""
    app, date = report.get("app") or "app", report.get("date") or "not recorded"
    dirs = [os.path.join(repo_root, "knowledge", "apps", slug_of(app), "discovered"),
            os.path.join(out, "discovered")]
    slugs = []
    for v in report.get("recommendations") or []:
        slug, text = v.get("key") or slug_of(v["cls"]), _card(v, app, date, clean)
        for folder in dirs:
            try:
                os.makedirs(folder, exist_ok=True)
                with open(os.path.join(folder, slug + ".md"), "w", encoding="utf-8") as handle:
                    handle.write(text)
            except OSError:
                pass
        slugs.append(slug)
    return slugs
