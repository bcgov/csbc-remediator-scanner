"""Validate and render the recommendation blocks. The advice text is agent data: it is checked, never trusted.
Only a CONFIRMED verification reaches this module; the status line is a constant the agent cannot change."""
import re

import risk_priority
import task_report_refs
import task_report_findings

STATUS = "Status: suggested. Not fixed. Needs a named human to apply and a re-check."
NONE = "No confirmed verification. No recommendation."
BANNED = re.compile(r"\b(fixed|resolved|remediated|patched)\b", re.I)
MARKUP = re.compile(r"[|`<>\[\]@&*#!]|://|www\.|\b\w+\.(com|org|net|io|edu|gov|dev|app)\b", re.I)
WEAKEN = re.compile(r"\b(disabl\w*|turn(ed|ing)? off|remov\w*|drop\w*|allow all|unsafe-inline|wildcard)\b"
                    r"[^.]{0,60}\b(csp|content-security-policy|hsts|strict-transport-security|x-frame-options|"
                    r"x-content-type-options|cors|tls|https|authentication|csrf|waf|firewall)\b", re.I)

FALLBACK = (("server", "Stop the web server from sending its product name and version in the Server header, "
             "for example through the server or proxy configuration."),
            ("csp", "Add a Content-Security-Policy header that lists the allowed sources for scripts and styles."),
            ("content-security", "Add a Content-Security-Policy header that lists the allowed sources for scripts and styles."),
            ("hsts", "Send a Strict-Transport-Security header on every HTTPS response."),
            ("frame", "Send an X-Frame-Options or frame-ancestors setting that blocks framing by other sites."),
            ("cookie", "Set the Secure, HttpOnly and SameSite attributes on the session cookies."))


def fallback(cls):
    """Generic advice for the class, labelled as such; empty when the class is unknown."""
    text = next((t for k, t in FALLBACK if k in str(cls).lower()), None)
    return f"(standard guidance for this finding type, the agent gave none) {text}" if text else None


def _prio(v, cvss):
    """Priority line built from the same CVSS the findings table shows."""
    p = v["prio"]
    if not cvss or not p:
        return p
    cve = p.get("cve") if str(p.get("cve")).startswith("CVE-") else None
    return risk_priority.assess(p.get("cwe"), cve, cvss["score"], cvss["rating"], p.get("effort"), v["cls"])


def validate(text, clean):
    """None when the text may be printed, else the reason it is rejected."""
    if text is None or text == "":
        return None
    if not isinstance(text, str) or not text.strip():
        return "not a text"
    if len(text) < 20:
        return "shorter than 20 characters"
    if not re.fullmatch(r"[\x20-\x7e]+", text):
        return "not plain ASCII"
    if WEAKEN.search(text):
        return "advises weakening a control"
    if MARKUP.search(text):
        return "contains markup or a link"
    if BANNED.search(text):
        return "claims a result"
    if clean(text) != text:
        return "contains a secret or an internal address"
    return None


def detail(items, cell):
    """One narrative block per confirmed verification (what Garage confirmed, its evidence and the
    limits), alongside the compact Findings table. Only confirmed verifications reach here."""
    out = []
    for v in items:
        out += [f"### [{cell(v['cls'])}](discovered/{task_report_findings.slug_of(v['cls'])}.md) "
                f"(recipe {cell(v['ref'])})", "",
                f"Garage 2.0 confirmed this hypothesis: {cell(v.get('summary') or v['cls'])}. "
                f"Checks recorded: {cell(v['checks'])}. Last control status: {cell(v['control'])}.", "",
                f"Evidence: sha256 {cell(v['sha'])}..., {cell(v['bytes'])} bytes, {v['n']} check(s), "
                "recorded in report.json; no raw response bodies are stored.", "",
                "Limitation: confirmed for the route, version and configuration tested on this run; "
                "an absent header is observed, not proven for every route.", ""]
    return out or ["No confirmed verification to detail."]


def section(items, clean, cell):
    """The section body: one block per confirmed verification, or one line when there is none."""
    out, first = [], {}
    for v in items:
        if v.get("cvss"):
            first.setdefault(v["cls"], v["cvss"])
    for i, v in enumerate(items, 1):
        v = {**v, "prio": _prio(v, v.get("cvss") or first.get(v["cls"]))}
        reason = validate(v.get("rec"), clean)
        if v.get("rec") in (None, ""):
            note = fallback(v["cls"]) or "no recommendation provided by the agent"
        else:
            note = f"Recommendation rejected: {reason}" if reason else v["rec"]
        out += [f"### R-{i:02d} {cell(v['cls'])} (recipe {cell(v['ref'])})", "",
                f"Recommendation (suggested, not applied): {cell(note)}", "",
                *task_report_refs.block(v),
                *([f"Priority: {v['prio']['priority']} ({cell(v['prio']['why'])})", ""] if v.get("prio") else []),
                f"Before: recipe_ref {cell(v['ref'])}; verdict confirmed; requests {v['n']}; "
                f"evidence sha256 {cell(v['sha'])}..., {cell(v['bytes'])} bytes", "", STATUS, ""]
    return out or [NONE]
