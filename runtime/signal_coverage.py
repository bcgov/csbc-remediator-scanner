"""Every distinct scan signal gets its own verify_candidate hypothesis, and the agent explores
deeper while budget remains. Signals are deduped by subject (their normalized name); a verify of
a different subject is never a repeat. Nothing here runs a request: it only shapes the planner."""

import json
import re

from . import context_routes


RULE = ("Every distinct signal in unverified_signals needs its own verify_candidate hypothesis (one per "
        "signal, a different subject is never a repeat). Do not finish while unverified_signals is "
        "not empty and budget remains; the first confirmed finding does not end the task. An intent in state "
        "'refused' carries its refusal reason: retry that signal once with a valid recipe, then move on.\n")
_WORDS = re.compile(r"[a-z0-9]{3,}")
_NOISE = {"header", "not", "set", "missing", "may", "the", "absent", "web", "browser", "disclosure"}


def _tokens(text):
    return {w for w in _WORDS.findall(str(text).lower()) if w not in _NOISE}


def _nodes(graph, kind):
    return [n for n in graph["exploration"]["nodes"] if n["kind"] == kind]


def signals(graph):
    """Distinct signal names from this task's scan facts, in first-seen order."""
    seen = {}
    for node in _nodes(graph, "fact"):
        payload = node.get("payload") or {}
        if payload.get("phase") != "scan":
            continue
        try:
            found = json.loads(payload.get("evidence") or "{}")["records"]["signals"]
        except (ValueError, KeyError, TypeError):
            continue
        try:
            omitted = list(json.loads(payload["evidence"])["records"]["signal_summary"]["rules"])  # compacted-away signals
        except (ValueError, KeyError, TypeError):
            omitted = []
        for signal in found + omitted:
            name = signal.get("name") if isinstance(signal, dict) else signal
            if isinstance(name, str):
                seen.setdefault(" ".join(sorted(_tokens(name))) or name.lower(), name[:80])
    return list(seen.values())


def pending(graph):
    """Signals no verify_candidate (sent or finished) names by claim, class or recipe reference."""
    sent = [(_tokens(json.dumps({k: v for k, v in (n.get("payload") or {}).get("recipe", {}).items()
                                 if k in ("recipe_ref", "hypothesis")})
                     + str(((n.get("payload") or {}).get("tags") or {}).get("vulnclass", ""))), n["state"] == "refused")
            for n in _nodes(graph, "intent") if n["tool"] == "verify_candidate"]
    # a refused recipe (DEV strike) leaves its signal open for one retry; the second refusal closes it as unverified
    return [s for s in signals(graph) if not any(
        _tokens(s) & t and (not refused or sum(bool(_tokens(s) & u) for u, r in sent if r) > 1) for t, refused in sent)]


def rule(task):
    return RULE if task.get("target") else ""


def data(snapshot, portfolio):
    """Extra task data for a scan task: knowledge-layer routes and the signals still unverified."""
    task = snapshot["task"]
    hints, left = (context_routes.candidate(task.get("app"), portfolio=portfolio), pending(snapshot["graph"])) if task.get("target") else ([], [])
    return {**({"candidate_routes": hints} if hints else {}), **({"unverified_signals": left} if left else {})}
