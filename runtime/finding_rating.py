"""The real CVSS rating of one finding node, from the CVSS vector the agent recorded in its evidence tags."""
import json

LEVELS = ("critical", "high", "medium", "low")


def rating(payload):
    """critical|high|medium|low from the scored CVSS vector in the node evidence; None when unscored (never guessed)."""
    from .hypothesis_event import _scored
    try:
        tags = (json.loads(payload.get("evidence") or "{}").get("tags")) or {}
        scored = _scored(tags.get("cvss"))
    except (ValueError, AttributeError, TypeError):
        return None
    level = str((scored or {}).get("rating") or "").lower()
    return level if level in LEVELS else None


def cwe(payload):
    try:
        return str((json.loads(payload.get("evidence") or "{}").get("tags") or {}).get("cwe") or "")
    except (ValueError, AttributeError, TypeError):
        return ""


def issue_identity(payload):
    """Where the issue is (route/location/endpoint recorded in the evidence), so two instances of one class stay distinct."""
    try:
        doc = json.loads(payload.get("evidence") or "{}")
    except (ValueError, AttributeError, TypeError):
        return ()
    tags, found = doc.get("tags") or {}, []
    if isinstance(doc, dict):
        garage = doc.get("garage") if isinstance(doc.get("garage"), dict) else {}
        checks = [c for c in garage.get("checks") or [] if isinstance(c, dict)]
        found = ([tags.get(k) for k in ("route", "endpoint", "location", "path", "method")]
                 + [garage.get("recipe_ref"), garage.get("claim")]
                 + [c.get(k) for c in checks for k in ("path", "url", "route", "uri")])
    return tuple(str(x).strip().lower() for x in found if x)


def findings(nodes):
    """Finding rows: finding nodes, scan candidates (Unrated) and Garage-confirmed verification facts (real CVSS rating)."""
    rows, seen = [], set()
    for n in nodes:
        p = n["payload"]
        verdict = p.get("verdict", "")
        if not (n["kind"] == "finding" or verdict == "candidate" or (verdict == "confirmed" and p.get("phase") == "verification")):
            continue
        key = (n["label"].strip().lower(), cwe(p), issue_identity(p))
        if key in seen:
            continue
        seen.add(key)
        row = {"label": n["label"], "verdict": verdict, "summary": p.get("summary", "")}
        if cwe(p):
            row["cwe"] = cwe(p)
        if rating(p):
            row["rating"] = rating(p)
        rows.append(row)
    return rows
