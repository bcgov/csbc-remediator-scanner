"""Render the report dict to one self-contained HTML page: no script, no external resource, every
data value cleaned and then HTML-escaped. Same sections as the markdown report (task_report_render)."""
import base64
import hashlib
import html
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # works under python3 -I
import task_report_html_cards as cards  # noqa: E402
from task_report_render import NR, UPDATE, clean  # noqa: E402

# A fixed stylesheet: its sha256 is added to the dashboard CSP (runtime/ui_view_data.inject_live),
# because a blob page inherits the CSP of the page that opened it.
CSS = ("body{font:15px/1.5 system-ui,sans-serif;max-width:60rem;margin:2rem auto;padding:0 1rem;"
       "color:#1d1d1f;background:#fff}h1{font-size:1.6rem}h2{margin-top:2rem;border-bottom:1px solid #ddd}"
       "table{border-collapse:collapse;width:100%;margin:.5rem 0}th,td{border:1px solid #ccc;padding:"
       ".35rem .5rem;text-align:left;vertical-align:top}th{background:#f2f2f4}.card{border:1px solid "
       "#bbb;border-radius:6px;padding:0 1rem;margin:1rem 0}.card:target{outline:3px solid #0a66c2}"
       "a{color:#0a66c2}.final{border-left:6px solid #0a66c2;background:#eef5fc;padding:.5rem 1rem;margin:1rem 0}"
       ".steps{display:grid;grid-template-columns:repeat(3,1fr);gap:1rem;margin:1rem 0}.step{border:1px "
       "solid #bbb;border-radius:6px;padding:.5rem 1rem}.step h2{margin:0;border:0;font-size:1.2rem}"
       ".step ul{padding-left:1.1rem}.ic{font-weight:700}.done{color:#1a7f37}.partial{color:#9a6700}"
       ".none{color:#6e6e73}@media(max-width:44rem),print{.steps{grid-template-columns:1fr}}"
       "@media(prefers-color-scheme:dark){body{color:#e8e8ea;background:#16161a}.final{background:#1d2a3a}"
       "th{background:#26262c}th,td,.card,.step{border-color:#444}a{color:#6cb0ff}.done{color:#56d364}"
       ".partial{color:#e3b341}.none{color:#9a9aa0}}")
STYLE_HASH = "sha256-" + base64.b64encode(hashlib.sha256(CSS.encode("utf-8")).digest()).decode("ascii")
POLICY = f"default-src 'none'; style-src '{STYLE_HASH}'; base-uri 'none'; form-action 'none'"


def esc(value):
    return html.escape(clean(" ".join(str(value).split())), quote=True)


def _p(*items):
    return [f"<p>{esc(i)}</p>" for i in items]


def _ul(items):
    return ["<ul>"] + [f"<li>{esc(i)}</li>" for i in items] + ["</ul>"] if items else _p(NR)


def _own(own):
    if not own:
        return _p("This task used only catalog tools (scan_nmap, scan_zap, verify_candidate).")
    summary = own.get("summary") or "not recorded (the task never reached its own close)."
    return _ul(own.get("steps") or []) + _p(f"Closing summary: {summary}")


def _recs(recs):
    out = []
    for i, v in enumerate(recs, 1):
        out += [f"<h3>R-{i:02d} {esc(v.get('cls', NR))} (recipe {esc(v.get('ref', NR))})</h3>"]
        pr = v.get("prio")
        out += _p(f"Recommendation (suggested, not applied): {cards.rec_note(v, clean)}",
                  *([f"Priority: {pr['priority']} ({pr['why']})"] if pr else []),
                  f"Before: recipe_ref {v.get('ref', NR)}; verdict confirmed; requests {v.get('n', NR)}; "
                  f"evidence sha256 {v.get('sha', NR)}..., {v.get('bytes', NR)} bytes",
                  "Status: suggested. Not fixed. Needs a named human to apply and a re-check.")
    return out or _p("No confirmed verification. No recommendation.")


STEPS = {  # section anchor -> (step heading, one line for a non-technical reader)
    "findings": ("FIND", "Find: the scan tools looked at the target and recorded candidate signals."),
    "evidence-detail": ("PROVE", "Prove: each candidate was checked again; it is confirmed or only provisional."),
    "recommendations": ("FIX", "Fix: advice for each confirmed finding. Suggested, not applied."),
}


ICON = {"done": "&#10003; done", "partial": "&#9680; partial", "none": "&#9675; not started"}


def _step_cards(r, recs):
    """FIND / PROVE / FIX cards in plain words; only recorded facts, no secrets, no code."""
    finds, tries = r.get("findings") or [], {}
    for f in finds:
        res = re.findall(r"Garage verification (\w+) \(", str(f.get("unproven") or ""))
        if res:
            key = (f.get("slug") or f.get("observation") or NR, "confirmed" if "confirmed" in res else res[0])
            tries[key] = tries.get(key, 0) + len(res)
    signals = [f.get("observation") for f in finds if not str(f.get("observation")).startswith("Garage 2.0")]
    checks = r.get("checks") or []
    nm = [c for c in checks if c.get("check") == "scan_nmap"]
    ncand = sum(1 for c in checks if c.get("check") == "verify_candidate")
    cov = r.get("coverage") or {}
    find = [f"nmap: {'no issues found' if nm and 'no signals' in str(nm[0].get('result')) else 'see checks'}"
            if nm else "nmap: not run", f"ZAP: {len(signals)} signal{'' if len(signals) == 1 else 's'}"] + [f"Signal: {s}" for s in signals]
    find.append(f"This scan checked {cov['covered_assets']} of {cov['total_assets']} parts in scope; "
                f"{cov['known_assets']} known for this app" if len(cov) == 3 else "Coverage: not recorded")
    prove = [f"Garage (our proof step) checked {ncand} candidate{'' if ncand == 1 else 's'}"] + [
        f"{str(k).replace('-', ' ')}: {res}" + (f" ({n} tries)" if n > 1 else "") for (k, res), n in tries.items()]
    if not ncand:
        prove = ["Garage (our proof step) has not checked any candidate yet"]
    prove += [f"{f.get('observation')}: provisional" for f in finds
              if "Garage verification" not in str(f.get("unproven")) and not str(f.get("observation")).startswith("Garage 2.0")]
    af = r.get("agent_found") or []
    find += [f"agent-found: {a}" for a in af]
    prove += [f"agent-found hypothesis, {a}" for a in af]
    fix = (["Suggested fix (not applied)"] if recs else ["No fix yet: nothing is proven"]) + [
        f"Priority {v['prio']['priority']}: {v.get('cls', NR)}: {v['prio']['why']}" for v in recs if v.get("prio")] + [
        "Next: pull request with the fix", "Next: retest"]
    st = [("done" if find else "none"), ("none" if not ncand else "done" if recs else "partial"),
          "partial" if recs else "none"]
    out = ['<div class="steps">']
    for (name, lines), state in zip((("FIND", find), ("PROVE", prove), ("FIX", fix)), st):
        out += [f'<div class="step"><h2>{name} <span class="ic {state}">{ICON[state]}</span></h2>']
        out += _ul(lines) + ["</div>"]
    final = f"Final result: {esc(r.get('verdict') or NR)}. {esc(r.get('summary') or NR)}"
    return [f'<div class="final"><strong>{final}</strong></div>'] + out + ["</div>"]


def render_html(r):
    """r is the cleaned report dict (report.json); missing keys print as "not recorded"."""
    g = lambda k, d=NR: r.get(k) if r.get(k) not in (None, "") else d
    recs, limits = g("recommendations", []), ", ".join(f"{k}={v}" for k, v in g("limits", {}).items())
    t = lambda head, rows: cards.table(head, [[esc(c) for c in row] for row in rows], esc)
    sections = [
        ("summary", "Summary", _p(g("summary"))),
        ("scope", "Target and scope", _p(
            f"Target recorded: {g('target')}" + (f" (lab container {r['lab_container']})"
                                                 if r.get("lab_container") else "") +
            f". Tools run: {', '.join(g('tools', [])) or NR}.",
            f"Budgets: {limits or NR}. Pre-approval ids: {', '.join(g('preapprovals', [])) or NR}.")),
        ("findings", "Findings", cards.findings_table(g("findings", []), recs, esc)
         if g("findings", []) else _p("No candidate signals were recorded.")),
        ("evidence-detail", "Detailed evidence and limitations",
         cards.cards(recs, g("app"), g("date"), esc, clean)),
        ("recommendations", "Recommendations (suggested, not applied)", _recs(recs)),
        ("observations", "Observations, not confirmed vulnerabilities", _ul(g("observations", []))),
        ("checks", "Other recorded checks", t(["Check", "Recorded result", "Scope of conclusion"], [
            [c.get("check", NR), c.get("result", NR), "that run only; not a proof about every route"]
            for c in g("checks", [])])),
        ("coverage", "Coverage limits", _p(g("digest"), "Not attempted: state-changing requests, "
                                           "authenticated checks, other services of the app, rate limits.")),
        ("evidence", "Evidence and next review", _ul(g("evidence", [])) + _p(
            "No raw response bodies are included. Image/commit and exact per-probe times are not recorded.")),
        ("pending", "Verifiable pending work", t(["Pending work", "Required evidence"], [
            [p.get("work", NR), p.get("required", NR)] for p in g("pending", [])])),
        ("own-path", "Own path", _own(r.get("own_path"))),
    ]
    title = f"{g('app')} security assessment report, {g('date')}"
    out = ["<!doctype html>", '<html lang="en"><head><meta charset="utf-8">',
           f'<meta http-equiv="Content-Security-Policy" content="{html.escape(POLICY)}">',
           '<meta name="viewport" content="width=device-width, initial-scale=1">',
           f"<title>{esc(title)}</title><style>{CSS}</style></head><body>", f"<h1>{esc(title)}</h1>"]
    out += _p("Owner: the repository owner. Owner acceptance: pending. No new target request was made while writing "
              "this report.", f"Authorized by: {g('authorized_by')}. Executed by: CSBC Remediator Scanner, as "
              f"{g('executor')}. Planner: {g('planner')}.",
              f"Task {g('task')}; status {g('status')}, verdict {g('verdict')}.",
              f"Update method: {UPDATE}. Remediation: no code changes performed.")
    out += _step_cards(r, recs)
    for anchor, head, body in sections:
        step = STEPS.get(anchor)
        if step:
            out += [f'<h2 id="step-{step[0].lower()}">{step[0]}</h2>'] + _p(step[1])
        out += [f'<h{3 if step else 2} id="sec-{anchor}">{esc(head)}</h{3 if step else 2}>'] + body
    return "\n".join(out + ["</body></html>"]) + "\n"
