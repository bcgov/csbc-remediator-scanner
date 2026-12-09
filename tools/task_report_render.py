"""Clean untrusted report text and render the markdown report; every printed value goes through _cell."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # works under python3 -I
import run_report  # noqa: E402
import task_report_custom_path  # noqa: E402
import task_report_findings  # noqa: E402
import task_report_rec  # noqa: E402

NR = "not recorded"
SECRET = re.compile(r"(bearer\s+[\w.~+/=-]{8,}|api[_-]?key\s*[:=]\s*\S+|passw(or)?d\s*[:=]\s*\S+)", re.I)
UPDATE = "generated from the runtime database by the report tool; no new scan and no target request"


def clean(value):
    """Every string is checked: secret-looking values become "[redacted]", internal addresses are masked."""
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    if isinstance(value, list):
        return [clean(v) for v in value]
    if not isinstance(value, str):
        return value
    if SECRET.search(value) or run_report.looks_secret(value):
        return "[redacted]"
    return run_report._scrub_internal(value).replace("[host omitted]", "[internal address]").replace(
        "[address omitted]", "[internal address]")


def _cell(value, limit=None):  # a report shows full values; truncate only when a caller sets a limit
    text = clean(" ".join(str(value).split()))  # clean first, (optionally) truncate, escape last
    return re.sub(r"([\\|<>\[\]`])", r"\\\1", text[:limit] if limit else text)


def _table(head, rows):
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + [
        "| " + " | ".join(_cell(c) for c in r) + " |" for r in rows]


STEPS = {  # report section -> (step heading, one line for a non-technical reader)
    "Findings": ("FIND", "Find: the scan tools looked at the target and recorded candidate signals."),
    "Detailed evidence and limitations": ("PROVE", "Prove: each candidate was checked again; it is confirmed or only provisional."),
    "Recommendations (suggested, not applied)": ("FIX", "Fix: advice for each confirmed finding. Suggested, not applied."),
}


def render(r):
    bullets = lambda items: [f"- {_cell(i)}" for i in items] or [f"- {NR}"]
    out = [f"# {_cell(r['app'])} security assessment report, {_cell(r['date'])}", "",
           "Owner: the repository owner. Owner acceptance: pending. No new target request was made while "
           "writing this report.",
           f"Authorized by: {_cell(r['authorized_by'])}. Executed by: CSBC Remediator Scanner, as "
           f"{_cell(r['executor'])}. Planner: {_cell(r['planner'])}.",
           f"Task {_cell(r['task'])}; status {_cell(r['status'])}, verdict {_cell(r['verdict'])}.",
           f"Update method: {UPDATE}. Remediation: no code changes performed."]
    limits = ", ".join(f"{k}={v}" for k, v in r["limits"].items())
    sections = [
        ("Summary", [_cell(r["summary"])]),
        ("Target and scope", ["Target recorded: `" + _cell(r["target"]) + "` (lab container `" +
                              _cell(r["lab_container"]) + "`). Tools run: " + (_cell(", ".join(r["tools"])) or NR) + ".",
                              f"Budgets: {_cell(limits)}. Pre-approval ids: "
                              f"{_cell(', '.join(r['preapprovals'])) or NR}."]),
        ("Findings", task_report_findings.findings_table(r["findings"], _cell)
         if r["findings"] else ["No candidate signals were recorded."]),
        ("Detailed evidence and limitations",
         task_report_rec.detail(r.get("recommendations") or [], _cell)),
        ("Recommendations (suggested, not applied)",
         task_report_rec.section(r.get("recommendations") or [], clean, _cell)),
        ("Observations, not confirmed vulnerabilities", bullets(r["observations"])),
        ("Other recorded checks", _table(["Check", "Recorded result", "Scope of conclusion"],
                                         [[c["check"], c["result"], "that run only; not a proof about every route"]
                                          for c in r["checks"]])),
        ("Coverage limits", [_cell(r["digest"]), "", "Not attempted: state-changing requests, authenticated "
                             "checks, other services of the app, rate limits."]),
        ("Evidence and next review", bullets(r["evidence"]) + ["", "No raw response bodies are included. "
                                                               "Image/commit and exact per-probe times are not recorded."]),
        ("Verifiable pending work", _table(["Pending work", "Required evidence"],
                                           [[p["work"], p["required"]] for p in r["pending"]])),
        ("Own path", task_report_custom_path.section(r.get("own_path"), clean, _cell)),
    ]
    for title, body in sections:
        step = STEPS.get(title)
        if step:
            out += ["", f"## {step[0]}", "", step[1]]
        out += ["", f"{'###' if step else '##'} {title}", ""] + body
    return "\n".join(out) + "\n"
