"""Build the report data and markdown for one runtime task, from rows decoded by task_report."""
import re
from collections import Counter

from task_report_render import NR
import task_report_std as std
import risk_priority
import task_report_findings as findings_mod

SEV = ("critical", "high", "medium", "low")
LABEL = {"not_evaluated": "no signals recorded", "candidate": "candidate signal (unverified)"}
def _prio(tags):
    cve, cv = tags.get("cve"), std.cvss(tags.get("cvss"))
    cve = cve if isinstance(cve, str) and re.fullmatch(r"CVE-\d{4}-\d{4,7}", cve) else None
    return risk_priority.assess(std.cwe(tags.get("cwe")), cve, cv and cv["score"], cv and cv["rating"],
                                cls=tags.get("vulnclass"))
def _verification(e):
    garage, tags = e["inner"].get("garage") or {}, e["inner"].get("tags") or {}
    checks = [c for c in garage.get("checks") or [] if isinstance(c, dict)]
    control = [c.get("http_status") for c in checks if c.get("kind") == "control"]
    text = ", ".join(f"{c.get('kind', NR)}/{c.get('http_status', NR)}/{c.get('outcome', NR)}" for c in checks)
    return {"cls": tags.get("vulnclass") or NR, "sev": tags.get("severity"), "summary": e["doc"].get("summary"),
            "status": garage.get("status") or NR, "checks": text or NR, "control": next((c for c in control if c not in (None, "not recorded")), (control or [NR])[-1]),
            "ref": garage.get("recipe_ref") or NR, "n": len(checks), "sha": (e["sha256"] or NR)[:16],
            "bytes": e["bytes"] if e["bytes"] is not None else NR,
            "rec": tags.get("recommendation") if garage.get("status") == "confirmed" else None,
            "cwe": std.cwe(tags.get("cwe")), "cvss": std.cvss(tags.get("cvss")), "loc": next((str(tags[k]).strip().lower() for k in ("route", "endpoint", "location", "path") if tags.get(k)), None),
            "origin": tags.get("origin"), "based_on": tags.get("based_on"), "prio": _prio(tags)}

def _by_class(verifs):
    groups = {}
    for v in verifs:
        groups.setdefault(v["cls"], []).append(v)
    return groups
def _headline(cls, vs):
    return (vs[0]["summary"] or cls) if len(vs) < 2 else f"Garage 2.0: {', '.join(f'{n} {s}' for s, n in Counter(v['status'] for v in vs).items())} for {cls}"

def _hypothesis(e):
    garage, tags = e["inner"].get("garage") or {}, e["inner"].get("tags") or {}
    key = tuple(p if isinstance(p, str) and p else None for p in (garage.get("recipe_ref"), tags.get("vulnclass")))
    return key if None not in key else key + (e["intent_id"],)


def analyze(task, nodes, events, evidence):
    """Turn decoded DB rows into the report dict; nothing is upgraded or guessed."""
    approvals = [e["message"] or "" for e in events if e["kind"] == "approval_preapproved"]
    names = [m.group(1) for a in approvals for m in [re.search(r"from ['\"]([^'\"]+)['\"]", a)] if m]
    ids = [m.group(1) for a in approvals for m in [re.search(r"'([^']*)'", a)] if m]
    done = [n for n in nodes if n["kind"] == "intent" and n["state"] == "completed"]
    notes = [m.group(1) for e in events if e["kind"] == "disclosure"
             for m in [re.search(r"accepted by (.+?)\.?$", e["message"] or "")] if m]
    own_path = [e["message"] for e in events if e["kind"] == "improvised"]
    own_summary = next((e["message"] for e in events if e["kind"] == "improvised_summary"), None)
    latest = {}
    for e in [x for x in evidence if x["doc"].get("phase") == "verification"]:
        key = _hypothesis(e)  # a later row with a partial key supersedes older rows sharing the part it knows
        latest = {k: v for k, v in latest.items() if len(key) == 2 or not set(key[:2]) & set(k[:2]) - {None}}
        latest[key] = e
    verifs = [_verification(e) for e in latest.values()]
    signals, used, facts = [], set(), []
    for node in nodes:
        if node["kind"] != "fact":
            continue
        text = str(node["data"].get("summary") or node["label"] or "")
        found = re.search(r"Signals:\s*(.+)", text)
        mine = [s.strip(" .") for s in found.group(1).split(";") if s.strip(" .")] if found else []
        signals = list(dict.fromkeys(signals + mine))
        facts += [] if mine or "Garage verification" in text else [text]
    verifs = findings_mod.collapse(verifs, signals)
    findings_mod.set_keys(verifs)
    findings = []
    for text, mine in zip(signals, findings_mod.assign(signals, verifs)):
        findings.append((text, mine))
        used.update(id(v) for v in mine)
    findings += [(_headline(c, vs), vs) for c, vs in _by_class([v for v in verifs if id(v) not in used]).items()]
    sev = lambda vs: str(vs[0]["sev"] if vs else "").strip().lower()
    cmap = std.scanner_cwes(evidence)  # CWE from the scanner; a verification inherits its signal's CWE
    for text, vs in findings:
        for v in vs:
            v["cwe"] = v["cwe"] or std.match(text, cmap)
    first = lambda vs, k: next((v[k] for v in sorted(vs, key=lambda v: v["status"] != "confirmed") if v[k]), None)
    rows = [{"id": f"F-{i:02d}", "severity": std.severity(first(vs, "cvss"), f"{sev(vs) if sev(vs) in SEV else NR}, provisional"),
             "cwe": std.match(text, cmap) or first(vs, "cwe"), "cvss": first(vs, "cvss"),
             "slug": next((v["key"] for v in vs if v["status"] == "confirmed"), None),
             "observation": text, "unproven": "; ".join(f"Garage verification {v['status']} ({v['ref']}): "
                 f"{v['checks']}" + (f" [agent-found, based on: {v['based_on']}]" if v.get("origin") else "") for v in sorted(vs, key=lambda v: v["status"] != "confirmed")) or "Not verified"}
            for i, (text, vs) in enumerate(findings, 1)]
    result = {x["intent_id"]: LABEL.get(x["doc"].get("verdict"), x["doc"].get("verdict")) for x in evidence}
    ok_cls = {v["cls"] for v in verifs if v["status"] == "confirmed"}  # a confirmed class is not "pending re-run"
    pending = [{"work": f"Re-run verification of {c}", "required": "A control request that succeeds (last "
                "control: " + "; ".join(f"{v['ref']} {v['control']}" for v in vs) + ") and a refuting attempt"}
               for c, vs in _by_class([v for v in verifs if v["status"] != "confirmed"]).items() if c not in ok_cls]
    pending.append({"work": "Owner review of the task result", "required": "Owner acceptance"})
    return {
        "app": task["app"] or NR, "date": task["day"], "task": task["id"], "planner": task["planner"] or NR,
        "status": task["status"] or NR, "verdict": task["verdict"] or NR,
        "authorized_by": ", ".join(dict.fromkeys(names)) or NR,
        "target": task["app"] or NR, "lab_container": task["target_obj"].get("lab_container") or NR,
        "executor": notes[0] if notes else NR, "summary": f"{len(signals)} candidate signal{'' if len(signals) == 1 else 's'} recorded; "
        f"{len(verifs)} sent to verification, {sum(v['status'] == 'confirmed' for v in verifs)} confirmed by "
        f"verification evidence; task status {task['status'] or NR}, verdict {task['verdict'] or NR}.",
        "tools": [f"{n} (x{c})" if c > 1 else n for n, c in Counter(n["tool"] or NR for n in done).items()],
        "limits": {k: task[k] if task[k] is not None else NR
                   for k in ("max_steps", "max_rounds", "max_seconds", "used_steps")},
        "preapprovals": list(dict.fromkeys(ids)), "findings": rows, "observations": list(dict.fromkeys(facts)),
        "recommendations": [v for v in verifs if v["status"] == "confirmed"],
        "checks": [{"check": n["tool"] or NR, "result": result.get(n["id"]) or NR} for n in done],
        "coverage": {k: v for n in nodes if n["kind"] == "digest" for k, v in n["data"].items()
                     if k in ("covered_assets", "total_assets", "known_assets")},
        "digest": ([n["label"] for n in nodes if n["kind"] == "digest"] or [NR])[-1],
        "evidence": [f"{e['doc'].get('phase') or 'evidence'}-{i}: sha256 {(e['sha256'] or NR)[:16]}..., "
                     f"{e['bytes'] if e['bytes'] is not None else NR} bytes"
                     for i, e in enumerate(evidence, 1)],
        "agent_found": [f"{v['cls']} (based on: {v['based_on']}): {v['status']}" for v in verifs if v.get("origin")],
        "pending": pending, "own_path": {"steps": own_path, "summary": own_summary} if own_path else None}
