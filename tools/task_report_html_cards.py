"""HTML Findings table and inline finding cards. A confirmed finding's ID links to an anchor inside
the same document (#<slug>), so the report view needs no file links and no extra requests.
The canonical cards stay in knowledge/apps/<app>/discovered/<slug>.md; this view copies their fields."""
import task_report_findings
import task_report_rec
import task_report_std as std

NR = "not recorded"
LIMIT = ("Limitation: confirmed for the route, version and configuration tested on this run; an absent "
         "header is observed, not proven for every route. A named human applies and re-checks.")


def rec_note(v, clean):
    """The recommendation text, only when task_report_rec.validate accepts it."""
    if v.get("rec") in (None, ""):
        return "No recommendation provided by the agent."
    reason = task_report_rec.validate(v.get("rec"), clean)
    return f"Recommendation rejected: {reason}" if reason else v["rec"]


def _slug(row, recs):
    """New reports store the slug; older ones are matched by the confirmed recipe ref."""
    cls = row.get("slug") or next((v.get("cls") for v in recs if
                                   f"confirmed ({v.get('ref')})" in str(row.get("unproven"))), None)
    return task_report_findings.slug_of(cls) if cls else None


def table(head, rows, esc):
    """rows hold already-escaped cell HTML."""
    th = "".join(f"<th>{esc(h)}</th>" for h in head)
    return [f"<table><thead><tr>{th}</tr></thead><tbody>"] + [
        "<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows] + ["</tbody></table>"]


def findings_table(rows, recs, esc):
    out = []
    for row in rows:
        slug, ident = _slug(row, recs), esc(row.get("id", NR))
        link = f'<a href="#{esc(slug)}">{ident}</a>' if slug else ident
        out.append([link, esc(row.get("severity", NR)), esc(std.chain(row)), esc(row.get("observation", NR)),
                    esc(row.get("unproven", NR))])
    return table(task_report_findings.HEAD, out, esc)


def unique(recs):
    """One card per slug, so every anchor id is unique."""
    seen = {}
    for v in recs:
        seen.setdefault(task_report_findings.slug_of(v.get("cls")), v)
    return seen


def cards(recs, app, date, esc, clean):
    """One <section id="slug"> per confirmed finding, with the same fields as the canonical card."""
    out = []
    for slug, v in unique(recs).items():
        fields = [("App / component", app), ("First recorded", date),
                  ("Severity", std.severity(v.get("cvss"), f"{v.get('sev') or NR}, provisional")),
                  ("CWE", f"CWE-{v['cwe']}" if v.get("cwe") else NR), ("CVE", std.NO_CVE[5:]),
                  ("CVSS v3.1", std.cvss_text(v.get("cvss"))), ("KEV", std.NO_KEV[5:]),
                  ("Evidence method", f"Garage 2.0 dynamic verification (recipe {v.get('ref', NR)})"),
                  ("Assessment", "Confirmed: the hypothesis survived the listed refutation attempts"),
                  ("Owner acceptance", "Pending"), ("Remediation", "Not started")]
        out += [f'<section class="card" id="{esc(slug)}">',
                f"<h3>{esc(v.get('cls', NR))}: {esc(v.get('summary') or v.get('cls', NR))}</h3>"]
        out += table(["Field", "Value"], [[esc(k), esc(x)] for k, x in fields], esc)
        out += ["<h4>Recorded evidence</h4>",
                f"<p>Garage 2.0 verdict confirmed. Checks: {esc(v.get('checks', NR))}. Last control "
                f"status: {esc(v.get('control') or NR)}.</p>",
                f"<p>Evidence sha256 {esc(v.get('sha', NR))}..., {esc(v.get('bytes', NR))} bytes, "
                f"{esc(v.get('n', NR))} check(s). No raw response bodies are stored.</p>",
                "<h4>Recommended remediation and recheck</h4>",
                f"<p>{esc(rec_note(v, clean))}</p>", f"<p>{esc(LIMIT)}</p>",
                '<p><a href="#sec-findings">Back to findings</a></p>', "</section>"]
    return out or ["<p>No confirmed verification to detail.</p>"]
