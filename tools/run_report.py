#!/usr/bin/env python3
"""Run report generator for CSBC Remediator Scanner.

Reads a "run bundle" (manifest.json plus evidence files) and writes
report.json and report.md. It runs no scanner and contacts no target. It fails closed: any invalid input means a non-zero exit and no output.
"""

import argparse
import base64
import binascii
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import stat
import sys
import tempfile
import unicodedata
from urllib.parse import unquote

if __package__:
    from .run_record import redact
else:
    from run_record import redact


SCHEMA_VERSION = 1
KIND = "csbc-remediator-scanner.run-report"
MARKER = "csbc-remediator-scanner run-report v1"
NOT_RECORDED = "not recorded"
ZERO_DIGEST = "0" * 64

VERDICTS = ("confirmed", "not_reproduced", "inconclusive", "blocked")
FINDING_STATES = ("candidate", "triaged", "confirmed", "fixed", "rejected")
SEVERITIES = ("info", "low", "medium", "high", "critical", NOT_RECORDED)

MAX_MANIFEST = 262144
MAX_FILES = 200
MAX_FILE = 1048576
MAX_TOTAL = 16 * 1048576
MAX_ITEMS = 200
MAX_TEXT_RAW = 2000
MAX_DEPTH = 32
EVIDENCE_SUFFIXES = (".json", ".txt", ".log")

RESULT_SCHEMA = "csbc.verification.result/v1"  # a result document that can back a confirmed status
PLACEHOLDER_BANNER = " Approvals on this run are placeholders, not authorization."
PLACEHOLDER_SENTENCE = (
    "Approvals marked as placeholder are placeholder values. They are not "
    "attestations and not real authorization."
)
GENERAL_DISCLAIMERS = (
    "This report is not an assessment verdict, an attestation or an owner "
    "approval.",
    "This report is not an OWASP or CWE certification. It does not state that "
    "any scanner ran, except for the tools that have a scenario in the table "
    "above.",
    "A tool signal or a candidate is not a confirmed finding.",
)

_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$")
_CODE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
_ACTOR = re.compile(r"^[A-Za-z0-9_. -]{1,64}$")
_REVISION = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")
_TIME = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)$")
_PATH = re.compile(r"^[A-Za-z0-9_./-]{1,200}$")
_ANCHOR = re.compile(r"^[A-Za-z0-9_./#:-]{1,200}$")
_LABEL = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")
_COMMAND = re.compile(r"^[A-Za-z0-9_./ =:,+@{}-]{1,200}$")
_BIDI = frozenset("\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069")
_BASE64 = re.compile(r"[A-Za-z0-9+/_-]{24,}={0,2}")
_HEX = re.compile(r"(?<![0-9A-Fa-f])(?:[0-9A-Fa-f]{2}){16,}(?![0-9A-Fa-f])")

# Every pattern is anchored on a literal word and every repeat is bounded, so the
# scan time stays linear in the text length (no retry from each start position).
_STRONG = (r"pass(?:word|wd|phrase)|pwd|secret|credential|private[ _-]?key|"
           r"client[ _-]?secret")
_WEAK = (r"token|api[ _-]?key|apikey|access[ _-]?key|session(?:[ _-]?id)?|sessid|bearer")
_TAIL = r"[A-Za-z0-9_.-]{0,40}"
_ID_CLASS = re.compile(
    r"(?i)(?:password|passwd|pwd|passphrase|secret|token|api[_-]?key|credential)[_.-]+"
    r"(?=[A-Za-z0-9_.-]{6,})(?:[A-Za-z0-9_.-]*\d[A-Za-z0-9_.-]*|[A-Za-z0-9]{16,})")
_SECRET_PATTERNS = [
    re.compile(r"-----BEGIN[\s\S]{0,40}?(?:KEY|PRIVATE)"),
    re.compile(r"(?i)\bbearer[ \t]{1,20}[A-Za-z0-9._~+/=-]{8,}"),
    re.compile(r"(?im)^[ \t]{0,20}[\"']?(?:authorization|cookie|set-cookie|x-api-key)[\"']?[ \t]{0,20}:[ \t]{0,20}\S+"),
    re.compile(r"(?i)[\"'](?:authorization|cookie|set-cookie|x-api-key)[\"']\s{0,20}:\s{0,20}[\"'](?!\[)[^\"']+[\"']"),
    # JSON-like pair: a key that holds a credential word anywhere in its name.
    re.compile(r"(?i)[\"'][A-Za-z0-9_.-]{0,40}(?:" + _STRONG + r")" + _TAIL +
               r"[\"']\s{0,20}:\s{0,20}[\"'](?!\[)[^\"']{1,}[\"']"),
    re.compile(r"(?i)[\"']pass[\"']\s{0,20}:\s{0,20}[\"'](?!\[)[^\"']{1,}[\"']"),
    re.compile(r"(?i)[\"'][A-Za-z0-9_.-]{0,40}(?:" + _WEAK + r")" + _TAIL +
               r"[\"']\s{0,20}:\s{0,20}[\"'](?!\[)[^\"']{3,}[\"']"),
    # key=value or key: value, for example db_password=x, GITHUB_TOKEN=x, aws_secret_access_key=x.
    re.compile(r"(?i)(?:" + _STRONG + r")" + _TAIL + r"[\"']?[ \t]{0,20}[:=][ \t]{0,20}[\"']?(?!\[)[^\s\"',;}]{3,}"),
    re.compile(r"(?i)(?:" + _WEAK + r")" + _TAIL + r"[\"']?[ \t]{0,20}[:=][ \t]{0,20}[\"']?(?!\[)[^\s\"',;}]{8,}"),
    re.compile(r"(?i)[?&](?:token|access_token|refresh_token|id_token|api[_-]?key|apikey|sig|"
               r"signature|password|pwd|secret|sessionid|sid)=[^&\s\"'#]{4,}"),
    re.compile(r"(?<![A-Za-z0-9])eyJ[\w-]{0,2000}\.[\w-]{2,2000}\.[\w-]{0,2000}"),
    re.compile(r"(?<![A-Za-z0-9])(?:sk|pk|rk)[-_](?:live[-_]|test[-_])?[A-Za-z0-9_-]{16,}"),
    re.compile(r"(?<![A-Za-z0-9])(?:AKIA|ASIA|AGPA|AIDA|AROA|ANPA|ANVA|AIPA)[0-9A-Z]{16}(?![A-Za-z0-9])"),
    re.compile(r"(?<![A-Za-z0-9])gh[pousr]_[A-Za-z0-9]{30,}"),
    re.compile(r"(?<![A-Za-z0-9])github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"(?<![A-Za-z0-9])glpat-[A-Za-z0-9_-]{16,}"),
    re.compile(r"(?<![A-Za-z0-9])npm_[A-Za-z0-9]{30,}"),
    re.compile(r"(?<![A-Za-z0-9])xox[a-z]-[A-Za-z0-9-]{10,}"),
    re.compile(r"(?i)hooks\.slack\.com/services/[A-Za-z0-9/_-]{8,}"),
    re.compile(r"(?<![A-Za-z0-9])AIza[0-9A-Za-z_-]{30,}"),
    re.compile(r"(?<![A-Za-z0-9])SG\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}"),
    re.compile(r"(?<![A-Za-z0-9+.-])[A-Za-z][A-Za-z0-9+.-]{0,31}://[^/\s:@]{0,256}:[^/\s@]{1,256}@"),
    # Command-line flags: --password x, --token=x, -p x, -phunter2, -u user:pass.
    re.compile(r"(?i)(?<![A-Za-z0-9-])--?(?:[a-z]+[-_])*(?:password|passwd|pass|pwd|passphrase|secret|token|"
               r"api[-_]?key|access[-_]?key|private[-_]?key|credential|secret[-_]?access[-_]?key|"
               r"client[-_]?secret)(?:[ \t]{1,20}|=)(?![\[{<$])[^\s]{3,}"),
    re.compile(r"(?<![A-Za-z0-9-])-p(?:[ \t]{1,5})?(?![\[{<$])(?=[^\s]{0,60}[A-Za-z])(?=[^\s]{0,60}\d)[^\s]{6,}"),
    re.compile(r"(?<![A-Za-z0-9-])(?:-u[ \t]{0,5}|--user[ \t=]{1,5})[^\s:]{1,64}:(?![\[{<$])(?=[^\s]{0,60}[A-Za-z])[^\s]{3,}"),
    # Short credential keys: pass, pswd, passwrd, pw.
    re.compile(r"(?i)(?<![A-Za-z])(?:pass|pswd|passwrd|pw)[\"']?[ \t]{0,20}[:=][ \t]{0,20}[\"']?"
               r"(?!\[|(?:true|false|null|none|ok|yes|no)\b)[^\s\"',;}]{3,}"),
    # Vendor token shapes.
    re.compile(r"(?<![A-Za-z0-9])hf_[A-Za-z0-9]{30,}"),
    re.compile(r"(?<![A-Za-z0-9])dckr_pat_[A-Za-z0-9_-]{20,}"),
    re.compile(r"(?<![A-Za-z0-9])pypi-[A-Za-z0-9_-]{30,}"),
    re.compile(r"(?<![A-Za-z0-9])gl(?:rt|pat|ptt|dt|soat)-[A-Za-z0-9_-]{16,}"),
    re.compile(r"(?<![A-Za-z0-9])whsec_[A-Za-z0-9]{20,}"),
    re.compile(r"(?<![A-Za-z0-9])SK[0-9a-fA-F]{32}(?![A-Za-z0-9])"),
    re.compile(r"(?i)\b(?:AccountKey|SharedAccessKey|SharedAccessSignature)=[A-Za-z0-9+/%]{30,}"),
    re.compile(r"(?<![A-Za-z0-9])(?:shpat|shpss|shpca)_[0-9a-fA-F]{24,}"),
    re.compile(r"(?<![A-Za-z0-9])(?:rubygems|dop_v1|sq0atp|sq0csp)[_-][A-Za-z0-9_-]{20,}"),
    re.compile(r"(?<![A-Za-z0-9])ya29\.[A-Za-z0-9_-]{20,}"),
]
_CONFUSABLES = str.maketrans({
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "х": "x",
    "і": "i", "ѕ": "s", "т": "t", "к": "k", "ο": "o", "α": "a",
    "ρ": "p", "τ": "t", "κ": "k", "ε": "e",
})
_UESC = re.compile(r"\\u([0-9a-fA-F]{4})|\\x([0-9a-fA-F]{2})")
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9.-]{1,255}\.[A-Za-z]{2,}")
_ADDRESS = re.compile(r"(?<![0-9])(?:\d{1,3}\.){3}\d{1,3}(?![0-9])")
MAX_SCAN_COST = 48 * 1048576
_scan_spent = 0


def reset_scan_budget():
    global _scan_spent
    _scan_spent = 0


def _spend(amount):
    """Cap the total text scanned in one run, so a hostile bundle cannot hold the CPU."""
    global _scan_spent
    _scan_spent += amount
    if _scan_spent > MAX_SCAN_COST:
        raise ReportError("the bundle is too large to scan safely")


_CLAIM = re.compile(r"(?i)\b(?:owasp|cwe)\b[^.\n]{0,40}\b(?:certif|complian|attest)")
_IPV4 = re.compile(r"^(?:\d{1,3}\.){3}\d{1,3}$")


class ReportError(ValueError):
    """The bundle is invalid or unsafe. Nothing is written."""


# ---------------------------------------------------------------- validation

def _normalise(text):
    """Remove format characters (zero-width, bidi) and fold look-alike forms."""
    if text.isascii():
        return text
    text = "".join(c for c in text if unicodedata.category(c) not in ("Cf", "Zl", "Zp"))
    text = unicodedata.normalize("NFKC", text)
    return "".join(c for c in text if unicodedata.category(c) not in ("Cf", "Zl", "Zp"))


def _decode_token(token):
    padded = token.rstrip("=")
    padded += "=" * (-len(padded) % 4)
    for table in (padded, padded.replace("-", "+").replace("_", "/")):
        try:
            data = base64.b64decode(table, validate=True)
        except (ValueError, binascii.Error):
            continue
        return data.replace(b"\0", b"").decode("utf-8", "ignore")
    return ""


def _decode_hex(token):
    try:
        return bytes.fromhex(token).replace(b"\0", b"").decode("utf-8", "ignore")
    except ValueError:
        return ""


_JSON_ESC = re.compile(r"\\([\"'\\/bfnrt])")
_JSON_MAP = {"b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t"}


def _unescape_one(match):
    char = match.group(1)
    return _JSON_MAP.get(char, char)


def _variants(clean):
    """The text, plus each simple encoding of it that could hide a credential."""
    yield clean
    if not clean.isascii():
        yield clean.translate(_CONFUSABLES)
    if "%" in clean:
        decoded = unquote(clean)
        if decoded != clean:
            yield decoded
    if "\\" in clean and ("\\u" in clean or "\\x" in clean):
        yield _UESC.sub(lambda m: chr(int(m.group(1) or m.group(2), 16)), clean)
    if "\\" in clean:
        # Credentials logged inside a JSON string: \"password\":\"x\" or password=\"x\".
        yield clean.replace('\\"', '"').replace("\\'", "'")
        text = _UESC.sub(lambda m: chr(int(m.group(1) or m.group(2), 16)), clean)
        for _ in range(4):
            text = _JSON_ESC.sub(_unescape_one, text)
            yield text


def _hit(text):
    return any(pattern.search(text) for pattern in _SECRET_PATTERNS)


def looks_secret(text):
    clean = _normalise(text)
    _spend(len(clean))
    seen = set()
    for variant in _variants(clean):
        if variant in seen:
            continue
        seen.add(variant)
        if _hit(variant):
            return True
        for token in _BASE64.findall(variant):
            decoded = _decode_token(token)
            if decoded and _hit(decoded):
                return True
        for token in _HEX.findall(variant):
            decoded = _decode_hex(token)
            if decoded and _hit(decoded):
                return True
    return False


_IPV6_RUN = re.compile(r"(?<![0-9A-Za-z_])[0-9A-Fa-f:.]{3,60}(?:%[A-Za-z0-9_.-]{1,32})?(?![0-9A-Za-z_])")
_NAME_RUN = re.compile(r"[A-Za-z0-9_.-]+")
_INTERNAL_SUFFIXES = frozenset(
    ("internal", "local", "corp", "lan", "home", "intranet", "private", "localhost"))


def _internal_v4(ip):
    return (ip.is_private and not ip.is_loopback) or ip.is_link_local


def _internal_v6(token):
    """True for unique-local, link-local, loopback and IPv4-mapped private IPv6."""
    token = token.split("%", 1)[0]
    for candidate in (token.rstrip("."), token.rstrip(".:")):
        if candidate.count(":") < 2:
            continue
        try:
            ip = ipaddress.IPv6Address(candidate)
        except ValueError:
            continue
        raw = ip.packed
        if ip.is_loopback or raw[0] & 0xFE == 0xFC or (raw[0] == 0xFE and raw[1] & 0xC0 == 0x80):
            return True
        mapped = ip.ipv4_mapped
        if mapped is not None and _internal_v4(mapped):
            return True
    return False


def _internal_host(text):
    """True if the text holds a host name that ends in an internal-only suffix."""
    for run in _NAME_RUN.findall(text):
        head, dot, tail = run.rstrip(".").rpartition(".")
        if dot and head and head[-1] != "." and tail.lower() in _INTERNAL_SUFFIXES:
            return True
    return False


def _scrub_internal(text):
    """Replace IPv6 internal addresses and internal host names with a marker."""
    if ":" in text:
        text = _IPV6_RUN.sub(lambda m: "[address omitted]" if _internal_v6(m.group()) else m.group(), text)
    return _NAME_RUN.sub(lambda m: "[host omitted]" if _internal_host(m.group()) else m.group(), text)


def _internal_address(text):
    """True if the text holds a private, link-local, unique-local or loopback
    IPv6 address, an IPv4-mapped private address, a private or link-local
    IPv4 address, or an internal host name. The scan is linear."""
    for match in _ADDRESS.findall(text):
        try:
            ip = ipaddress.IPv4Address(match)
        except ValueError:
            continue
        if _internal_v4(ip):
            return True
    if ":" in text:
        for match in _IPV6_RUN.finditer(text):
            if _internal_v6(match.group()):
                return True
    return _internal_host(text)


def looks_secret_identifier(text):
    """Stricter check for identifier-class fields: names, ids, codes, paths, labels."""
    if looks_secret(text):
        return True
    clean = _normalise(text)
    return bool(_ID_CLASS.search(clean) or _EMAIL.search(clean) or _ADDRESS.search(clean)
                or _internal_address(clean))


def _text(value, field, limit=200):
    if not isinstance(value, str) or not value.strip() or len(value) > MAX_TEXT_RAW:
        raise ReportError(f"{field}: must be a short non-empty string")
    if any(ord(char) < 32 and char not in "\t\n\r" for char in value):
        raise ReportError(f"{field}: control characters are not allowed")
    if any(char in _BIDI for char in value):
        raise ReportError(f"{field}: bidirectional override characters are not allowed")
    clean = _normalise(value)
    if looks_secret(clean):
        raise ReportError(f"{field}: looks like a credential; refused")
    clean = _scrub_internal(clean)
    if _CLAIM.search(clean):
        raise ReportError(f"{field}: must not claim OWASP or CWE certification")
    return redact(clean, limit)


def _match(value, pattern, field):
    if not isinstance(value, str) or not pattern.fullmatch(value):
        raise ReportError(f"{field}: invalid value")
    return value


def _keys(value, required, optional, field):
    if not isinstance(value, dict):
        raise ReportError(f"{field}: must be an object")
    keys = set(value)
    if not set(required) <= keys or keys - set(required) - set(optional):
        raise ReportError(f"{field}: unexpected or missing keys")
    return value


def _list(value, field, limit=MAX_ITEMS):
    if not isinstance(value, list) or len(value) > limit:
        raise ReportError(f"{field}: must be a list of at most {limit} items")
    return value


def _count(value, field):
    if type(value) is not int or not 0 <= value <= 10**6:
        raise ReportError(f"{field}: must be a non-negative integer")
    return value


def _time(value, field):
    return _match(value, _TIME, field)


def _rel(value, field):
    _match(value, _PATH, field)
    if any(part in {"", ".", ".."} for part in value.split("/")):
        raise ReportError(f"{field}: must be a relative path inside the run bundle")
    return value


def _evidence_rel(value, field):
    _rel(value, field)
    if value == "manifest.json":
        raise ReportError(f"{field}: manifest.json is not an evidence file")
    if not value.endswith(EVIDENCE_SUFFIXES):
        raise ReportError(f"{field}: evidence must be a .json, .txt or .log file")
    return value


def _ident(value, field):
    """Refuse a credential, an email address or an IP address in an identifier-class value."""
    if looks_secret_identifier(value):
        raise ReportError(f"{field}: looks like a credential or personal data; refused")
    return value


def _target(value, salt, field):
    """Keep a short label. Store anything else only as a salted hash. The salt
    is random for each run and is never written, so the hash cannot be
    brute-forced from the report."""
    if value is None:
        return None
    if not isinstance(value, str) or not value or len(value) > 500:
        raise ReportError(f"{field}: invalid value")
    if looks_secret(value):
        raise ReportError(f"{field}: looks like a credential; refused")
    if _LABEL.fullmatch(value) and not _IPV4.fullmatch(value):
        return {"label": _ident(value, field)}
    digest = hashlib.sha256(f"{salt}\0{value}".encode("utf-8")).hexdigest()[:16]
    return {"hash": digest}


def validate_manifest(raw):
    """Return a normalized, redacted copy of the manifest or raise ReportError."""
    top = _keys(raw, {"schema_version", "app", "run", "revision", "actor",
                      "started_at", "finished_at", "scenarios",
                      "not_run", "findings", "approvals", "remaining"},
                {"evidence", "tool_runs"}, "manifest")
    if type(top["schema_version"]) is not int or top["schema_version"] != 1:
        raise ReportError("manifest: schema_version must be 1")
    app = _ident(_match(top["app"], _ID, "app"), "app")
    run = _ident(_match(top["run"], _ID, "run"), "run")
    revision = top["revision"]
    if revision != NOT_RECORDED:
        _match(revision, _REVISION, "revision")
    actor = _ident(_match(top["actor"], _ACTOR, "actor"), "actor")
    started = _time(top["started_at"], "started_at")
    finished = _time(top["finished_at"], "finished_at")
    salt = secrets.token_hex(16)

    scenarios = []
    seen = set()
    for index, item in enumerate(_list(top["scenarios"], "scenarios")):
        field = f"scenarios[{index}]"
        item = _keys(item, {"tool", "name", "status", "expected"},
                     {"reason_code", "result_file", "target", "note"}, field)
        tool = _ident(_match(item["tool"], _ID, f"{field}.tool"), f"{field}.tool")
        name = _ident(_match(item["name"], _ID, f"{field}.name"), f"{field}.name")
        status, expected = item["status"], item["expected"]
        if status not in VERDICTS or expected not in VERDICTS:
            raise ReportError(f"{field}: status and expected must be one of {', '.join(VERDICTS)}")
        if (tool, name) in seen:
            raise ReportError(f"{field}: duplicate tool and name")
        seen.add((tool, name))
        result_file = item.get("result_file")
        if result_file is not None:
            _ident(_evidence_rel(result_file, f"{field}.result_file"), f"{field}.result_file")
        if status == "confirmed" and result_file is None:
            raise ReportError(f"{field}: a confirmed status needs a result_file")
        reason = item.get("reason_code")
        if reason is not None:
            _ident(_match(reason, _CODE, f"{field}.reason_code"), f"{field}.reason_code")
        scenarios.append({
            "tool": tool, "name": name, "status": status, "expected": expected,
            "match": status == expected, "reason_code": reason,
            "result_file": result_file,
            "note": _text(item["note"], f"{field}.note", 200) if "note" in item else None,
            "target": _target(item.get("target"), salt, f"{field}.target"),
        })

    not_run = []
    for index, item in enumerate(_list(top["not_run"], "not_run")):
        field = f"not_run[{index}]"
        item = _keys(item, {"item", "reason"}, set(), field)
        not_run.append({"item": _text(item["item"], f"{field}.item", 160),
                        "reason": _text(item["reason"], f"{field}.reason", 300)})

    findings = []
    seen = set()
    for index, item in enumerate(_list(top["findings"], "findings")):
        field = f"findings[{index}]"
        item = _keys(item, {"id", "state", "title"},
                     {"severity", "evidence_files", "anchors"}, field)
        fid = _ident(_match(item["id"], _ID, f"{field}.id"), f"{field}.id")
        if fid in seen:
            raise ReportError(f"{field}: duplicate id")
        seen.add(fid)
        if item["state"] not in FINDING_STATES:
            raise ReportError(f"{field}.state: must be one of {', '.join(FINDING_STATES)}")
        severity = item.get("severity", NOT_RECORDED)
        if severity not in SEVERITIES:
            raise ReportError(f"{field}.severity: invalid value")
        files = [_ident(_evidence_rel(f, f"{field}.evidence_files"), f"{field}.evidence_files")
                 for f in _list(item.get("evidence_files", []), f"{field}.evidence_files", 20)]
        if item["state"] in ("confirmed", "fixed") and not files:
            raise ReportError(f"{field}: state {item['state']} needs evidence_files")
        anchors = [_ident(_match(a, _ANCHOR, f"{field}.anchors"), f"{field}.anchors")
                   for a in _list(item.get("anchors", []), f"{field}.anchors", 20)]
        if any(".." in a.split("/") or a.startswith("/") for a in anchors):
            raise ReportError(f"{field}.anchors: must stay relative")
        findings.append({"id": fid, "state": item["state"], "severity": severity,
                         "title": _text(item["title"], f"{field}.title", 160),
                         "evidence_files": sorted(set(files)), "anchors": anchors})

    tool_runs = []
    for index, item in enumerate(_list(top.get("tool_runs", []), "tool_runs", 50)):
        field = f"tool_runs[{index}]"
        item = _keys(item, {"tool"}, {"command", "exit_code"}, field)
        tool = _ident(_match(item["tool"], _ID, f"{field}.tool"), f"{field}.tool")
        if tool in {t["tool"] for t in tool_runs}:
            raise ReportError(f"{field}.tool: duplicate tool")
        command = item.get("command")
        if command is not None:
            _match(command, _COMMAND, f"{field}.command")
            if looks_secret(command):
                raise ReportError(f"{field}.command: looks like a credential; refused")
        code = item.get("exit_code")
        if code is not None and (type(code) is not int or not -255 <= code <= 255):
            raise ReportError(f"{field}.exit_code: invalid value")
        tool_runs.append({"tool": tool, "command": command, "exit_code": code})

    approvals = []
    for index, item in enumerate(_list(top["approvals"], "approvals", 50)):
        field = f"approvals[{index}]"
        item = _keys(item, {"kind", "placeholder"}, set(), field)
        if type(item["placeholder"]) is not bool:
            raise ReportError(f"{field}.placeholder: must be true or false")
        approvals.append({"kind": _ident(_match(item["kind"], _ID, f"{field}.kind"), f"{field}.kind"),
                          "placeholder": item["placeholder"]})

    remaining = []
    for i, t in enumerate(_list(top["remaining"], "remaining", 50)):
        if isinstance(t, dict):
            t = _keys(t, {"text"}, {"optional"}, f"remaining[{i}]")
            if type(t.get("optional", False)) is not bool:
                raise ReportError(f"remaining[{i}].optional: must be true or false")
            remaining.append({"text": _text(t["text"], f"remaining[{i}].text", 300),
                              "optional": t.get("optional", False)})
        else:
            remaining.append({"text": _text(t, f"remaining[{i}]", 300), "optional": False})

    extra = [_ident(_evidence_rel(f, "evidence"), "evidence") for f in _list(top.get("evidence", []), "evidence", MAX_FILES)]

    return {"app": app, "run": run, "revision": revision, "actor": actor,
            "started_at": started, "finished_at": finished,
            "scenarios": scenarios,
            "not_run": not_run, "findings": findings, "approvals": approvals,
            "remaining": remaining, "extra_evidence": extra,
            "tool_runs": tool_runs}


# ------------------------------------------------------------------ file I/O

def _read_regular(base, rel, limit):
    """Read one regular file under base. Refuse symlinks and anything outside."""
    current = base
    parts = rel.split("/")
    for index, part in enumerate(parts):
        current = current / part
        try:
            info = os.lstat(current)
        except OSError:
            raise ReportError(f"evidence file missing or unreadable: {rel}") from None
        if stat.S_ISLNK(info.st_mode):
            raise ReportError(f"evidence path uses a symbolic link: {rel}")
        last = index == len(parts) - 1
        if last and not stat.S_ISREG(info.st_mode):
            raise ReportError(f"evidence is not a regular file: {rel}")
        if not last and not stat.S_ISDIR(info.st_mode):
            raise ReportError(f"evidence path is not inside a directory: {rel}")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(current, flags)
    except OSError:
        raise ReportError(f"evidence file unreadable: {rel}") from None
    with os.fdopen(fd, "rb") as handle:
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            raise ReportError(f"evidence is not a regular file: {rel}")
        data = handle.read(limit + 1)
    if len(data) > limit:
        raise ReportError(f"file exceeds the size limit: {rel}")
    return data


def _loads(raw, what):
    """Parse UTF-8 JSON. Cap the nesting depth before the parser sees it."""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise ReportError(f"{what} is not valid UTF-8") from None
    depth, in_string, escaped = 0, False, False
    for char in text:
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
        elif char == '"':
            in_string = True
        elif char in "[{":
            depth += 1
            if depth > MAX_DEPTH:
                raise ReportError(f"{what}: JSON nesting is deeper than {MAX_DEPTH}")
        elif char in "]}":
            depth -= 1
    def pairs(items):
        keys = [key for key, _ in items]
        if len(set(keys)) != len(keys):
            raise _Refused(f"{what}: duplicate key in a JSON object")
        return dict(items)

    def whole(digits):
        if len(digits) > 100:
            raise _Refused(f"{what}: an integer has too many digits")
        return int(digits)

    try:
        return json.loads(text, object_pairs_hook=pairs, parse_int=whole)
    except _Refused:
        raise
    except (ValueError, RecursionError):
        raise _NotJson(f"{what} is not valid JSON") from None


class _Refused(ReportError):
    """The JSON text is hostile (duplicate keys, huge integers). Never benign."""


class _NotJson(ReportError):
    """The bytes are not JSON. Evidence may be plain text, so this can be benign."""


def _check_evidence(rel, data):
    """Refuse unsafe evidence. Return the parsed JSON document or None."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise ReportError(f"evidence file is not valid UTF-8: {rel}") from None
    if "\0" in text:
        raise ReportError(f"evidence file holds a NUL character: {rel}")

    def unsafe(value):
        if not value.isascii() and any(unicodedata.category(char) == "Cf" for char in value):
            raise ReportError(f"evidence file holds a format or bidirectional character: {rel}")
        if looks_secret(value):
            raise ReportError(f"evidence file looks like it holds a credential; refused: {rel}")
        if _EMAIL.search(value) or _internal_address(value):
            raise ReportError(f"evidence file holds an email address or an internal IP address or host name: {rel}")

    unsafe(text)
    if not rel.endswith(".json"):
        return None
    try:
        document = _loads(data, f"evidence file {rel}")
    except _NotJson:
        return None
    unsafe(json.dumps(document, ensure_ascii=False))
    _check_credential_keys(rel, document)
    return document


_CRED_KEY = re.compile(
    r"(?i)(?:password|passwd|passphrase|pwd|pswd|passwrd|secret|token|api[ _-]?key|apikey|"
    r"access[ _-]?key|private[ _-]?key|credential|authorization|cookie|bearer|session[ _-]?id|sessid)"
    r"|(?<![A-Za-z])(?:pass|pw)(?![a-z])")
_CRED_KEY_CAMEL = re.compile(r"(?:Password|Passwd|Secret|Token|ApiKey|AccessKey|PrivateKey|Credential|Pass|Pw)(?![a-z])")
# Counters such as max_tokens or token_count hold numbers, not credentials.
_COUNT_KEY = re.compile(r"(?i)(?:^|[_.-])(?:max|min|total|num|n|count|limit)[_.-]?tokens?$|"
                        r"tokens?[_.-]?(?:count|limit|used|total|usage|budget)$|^tokens$")


def _check_credential_keys(rel, document):
    """Walk parsed JSON. A non-empty value under a credential-looking key must be exactly [redacted]."""
    stack = [document]
    nodes = 0
    while stack:
        node = stack.pop()
        nodes += 1
        if nodes > 200000:
            raise ReportError(f"evidence file has too many JSON nodes: {rel}")
        if isinstance(node, list):
            stack.extend(node)
        elif isinstance(node, dict):
            for key, value in node.items():
                _spend(len(key))
                clean = _normalise(key)
                if (_CRED_KEY.search(clean) or _CRED_KEY_CAMEL.search(clean)) \
                        and not (isinstance(value, (int, float)) and not isinstance(value, bool)
                                 and _COUNT_KEY.search(clean)):
                    empty = value is None or value is False or value == "" or value == [] or value == {}
                    if not empty and value != "[redacted]":
                        raise ReportError(f"evidence file holds a value under a credential key; refused: {rel}")
                stack.append(value)


def _result_problem(document):
    """Why a document cannot back a confirmed result, or None if it can."""
    if document.get("schema") != RESULT_SCHEMA:
        return "it has no result schema id"
    limits = document.get("limitations")
    if not (isinstance(limits, list) and limits
            and all(isinstance(item, str) and item.strip() for item in limits)):
        return "it has no limitations list"
    return None


def load_bundle(run_dir):
    """Read and validate a bundle. Return (manifest, evidence) where evidence
    maps path -> bytes."""
    base = Path(os.path.realpath(run_dir))
    if not base.is_dir():
        raise ReportError("run directory not found")
    raw = _read_regular(base, "manifest.json", MAX_MANIFEST)
    try:
        parsed = _loads(raw, "manifest.json")
    except _NotJson:
        raise ReportError("manifest.json is not valid UTF-8 JSON") from None
    reset_scan_budget()
    manifest = validate_manifest(parsed)

    paths = set(manifest["extra_evidence"])
    for scenario in manifest["scenarios"]:
        if scenario["result_file"]:
            paths.add(scenario["result_file"])
    for finding in manifest["findings"]:
        paths.update(finding["evidence_files"])
    if len(paths) > MAX_FILES:
        raise ReportError("too many evidence files")

    evidence = {}
    documents = {}
    total = 0
    for rel in sorted(paths):
        data = _read_regular(base, rel, MAX_FILE)
        total += len(data)
        if total > MAX_TOTAL:
            raise ReportError("evidence exceeds the total size limit")
        documents[rel] = _check_evidence(rel, data)
        evidence[rel] = data

    owners = {}
    for scenario in manifest["scenarios"]:
        rel = scenario["result_file"]
        if rel:
            if rel in owners:
                raise ReportError(
                    f"scenario {scenario['tool']}/{scenario['name']}: result file {rel} already "
                    f"backs scenario {owners[rel]}; one result file cannot back two scenarios")
            owners[rel] = f"{scenario['tool']}/{scenario['name']}"
    for scenario in manifest["scenarios"]:
        rel = scenario["result_file"]
        label = f"scenario {scenario['tool']}/{scenario['name']}"
        document = documents.get(rel) if rel else None
        if isinstance(document, dict) and "status" in document \
                and document["status"] != scenario["status"]:
            raise ReportError(f"{label}: status differs from its result file; "
                              "a manifest cannot override the evidence")
        if isinstance(document, dict) and "expected" in document \
                and document["expected"] != scenario["expected"]:
            raise ReportError(f"{label}: expected differs from its result file")
        if scenario["status"] == "confirmed":
            if not (isinstance(document, dict) and document.get("status") == "confirmed"):
                raise ReportError(f"{label}: a confirmed status needs a result file that is a "
                                  "JSON object with status confirmed")
            problem = _result_problem(document)
            executor = document.get("executor")
            if problem is None and document.get("phase") != scenario["name"]:
                problem = "its phase must equal the scenario name"
            if problem is None and not (isinstance(executor, dict)
                                        and executor.get("name") == scenario["tool"]):
                problem = "its executor name must equal the tool"
            if problem:
                raise ReportError(f"{label}: a confirmed status needs a result document that is "
                                  f"a verification result: {problem}")
    for finding in manifest["findings"]:
        if finding["state"] not in ("confirmed", "fixed"):
            continue
        for rel in finding["evidence_files"]:
            document = documents.get(rel)
            if not (isinstance(document, dict)
                    and finding["state"] in (document.get("state"), document.get("status"))):
                raise ReportError(
                    f"finding {finding['id']}: state {finding['state']} needs each evidence "
                    f"file to be a JSON object with that state or status: {rel}")
            problem = _result_problem(document)
            if problem:
                raise ReportError(
                    f"finding {finding['id']}: state {finding['state']} needs each evidence "
                    f"file to be a verification result: {problem}: {rel}")
    return manifest, evidence


# ------------------------------------------------------------------ the report

def _digest(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(encoded.encode("ascii")).hexdigest()


def report_digest(report):
    """Digest of the whole report without the two digest fields."""
    body = {key: value for key, value in report.items() if key != "report_digest"}
    body["evidence"] = {key: value for key, value in report["evidence"].items() if key != "digest"}
    return _digest(body)


def decide_banner(counts, finding_counts, mismatches, has_items):
    """The one rule for the banner."""
    confirmed = counts["confirmed"] + finding_counts["confirmed"] + finding_counts["fixed"]
    if mismatches:
        return "mismatch"
    if not has_items:
        return "empty"
    if counts["blocked"]:
        return "blocked"
    return "confirmed" if confirmed else "candidate"


def banner_text(banner, counts, finding_counts, mismatches, not_run, placeholder):
    """The one wording for each banner."""
    sure = finding_counts["confirmed"] + finding_counts["fixed"]
    open_findings = finding_counts["candidate"] + finding_counts["triaged"]
    if banner == "mismatch":
        text = (f"MISMATCH: {mismatches} scenario result(s) differ from the expected "
                "status. Do not read this run as a pass.")
    elif banner == "empty":
        text = ("No results. This run recorded no scenario results and no findings. "
                "This is not a pass.")
    elif banner == "blocked":
        text = (f"BLOCKED: {counts['blocked']} scenario(s) were blocked and gave no result. "
                "This is not a pass.")
    elif banner == "confirmed":
        if counts["confirmed"]:
            text = (f"Confirmed fixture result present: {counts['confirmed']} scenario(s) "
                    "confirmed. A fixture result is not an assessment verdict.")
            if sure:
                text += f" {sure} finding(s) are confirmed or fixed."
        else:
            text = (f"Confirmed finding present: {sure} finding(s) are confirmed or fixed. "
                    "A finding in this report is not an assessment verdict.")
        also = []
        if counts["not_reproduced"]:
            also.append(f"{counts['not_reproduced']} not reproduced")
        if counts["inconclusive"]:
            also.append(f"{counts['inconclusive']} inconclusive")
        if open_findings:
            also.append(f"{open_findings} finding(s) still candidate or triaged")
        if also:
            text += " Also: " + ", ".join(also) + "."
    elif open_findings:
        text = ("Candidate results only. No scenario is confirmed and no finding is "
                "confirmed or fixed.")
    else:
        text = (f"No confirmed result. {counts['not_reproduced']} scenario(s) not reproduced, "
                f"{counts['inconclusive']} inconclusive, {finding_counts['rejected']} "
                "finding(s) rejected. This is not a pass.")
    if not_run and banner not in ("mismatch", "empty"):
        text += f" {not_run} item(s) were not run; see the Not run list."
    if placeholder:
        text += PLACEHOLDER_BANNER
    return text


def _overall(manifest):
    scenarios, findings = manifest["scenarios"], manifest["findings"]
    counts = {status: 0 for status in VERDICTS}
    for scenario in scenarios:
        counts[scenario["status"]] += 1
    mismatches = sum(1 for s in scenarios if not s["match"])
    finding_counts = {state: 0 for state in FINDING_STATES}
    for finding in findings:
        finding_counts[finding["state"]] += 1
    not_run = len(manifest["not_run"])
    banner = decide_banner(counts, finding_counts, mismatches, bool(scenarios or findings))
    placeholder = any(a["placeholder"] for a in manifest["approvals"])
    text = banner_text(banner, counts, finding_counts, mismatches, not_run, placeholder)
    return {"banner": banner, "banner_text": text, "mismatches": mismatches,
            "scenario_counts": counts, "finding_counts": finding_counts,
            "not_run": not_run}


def build_report(manifest, evidence):
    files = [{"bytes": len(data), "path": rel, "sha256": hashlib.sha256(data).hexdigest()}
             for rel, data in sorted(evidence.items())]
    tools = sorted({s["tool"] for s in manifest["scenarios"]})
    limits = list(GENERAL_DISCLAIMERS)
    if any(a["placeholder"] for a in manifest["approvals"]):
        limits.insert(0, PLACEHOLDER_SENTENCE)
    report = {
        "schema_version": SCHEMA_VERSION, "kind": KIND,
        "app": manifest["app"], "run": manifest["run"], "revision": manifest["revision"],
        "heading": f"Run results for {manifest['app']} at revision {manifest['revision']}",
        "actor": manifest["actor"], "started_at": manifest["started_at"],
        "finished_at": manifest["finished_at"],
        "overall": _overall(manifest),
        "scenarios": manifest["scenarios"], "tools": tools,
        "tool_runs": manifest.get("tool_runs", []),
        "not_run": manifest["not_run"], "findings": manifest["findings"],
        "approvals": manifest["approvals"],
        "limits": limits, "remaining": manifest["remaining"],
        "evidence": {"files": files, "digest": _digest(files)},
    }
    # The Markdown rendering is hashed with the digest line set to zeros, so the hash
    # can be recomputed from the written file. The hash is part of the digested body.
    report["report_digest"] = ZERO_DIGEST
    report["md_sha256"] = hashlib.sha256(render_md(report).encode("utf-8")).hexdigest()
    report["report_digest"] = report_digest(report)
    return report


def render_json(report):
    return json.dumps(report, indent=2, sort_keys=True, ensure_ascii=True) + "\n"


_LINKS = re.compile(r"(?i)\b(?:[a-z][a-z0-9+.-]{0,31}:(?=//)|mailto:|www\.)")
_DOMAIN = re.compile(r"(?i)\b([a-z0-9-]{1,63})\.(?=[a-z]{2,24}\b)")


def _escape(text):
    text = str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = text.replace("\\", "\\\\")
    for char in "|`[]*_~":
        text = text.replace(char, "\\" + char)
    return text


def _md(text):
    """Escape one value for Markdown text and break every autolink."""
    text = _escape(text)
    text = _LINKS.sub(lambda m: m.group(0).replace(":", "&#58;").replace(".", "&#46;"), text)
    text = _DOMAIN.sub(lambda m: m.group(1) + "&#46;", text)
    return text.replace("@", "&#64;")


def _code(text):
    """One value inside a code span. A backtick cannot be escaped there, so drop it."""
    return str(text).replace("`", "'")


def _mark(scenario):
    if not scenario["match"]:
        return f"❌ MISMATCH (expected `{scenario['expected']}`)"
    prefix = "✅ " if scenario["status"] == "confirmed" else ""
    return f"{prefix}matches expected (`{scenario['status']}`)"


def _target_text(target):
    if not target:
        return NOT_RECORDED
    return target["label"] if "label" in target else f"hash {target['hash']}"


def _run_for(report, tool):
    for run in report.get("tool_runs", []):
        if run["tool"] == tool:
            return run
    return None


def _run_text(run):
    """The group heading tail: (`command`) -> exit N. Empty if nothing is recorded."""
    parts = []
    if run and run["command"]:
        parts.append(f"(`{_code(run['command'])}`)")
    if run and run["exit_code"] is not None:
        parts.append(f"-> exit {run['exit_code']}")
    return " ".join(parts)


def _remaining_text(item):
    return item["text"] + (" (optional)" if item["optional"] else "")


def render_md(report):
    over = report["overall"]
    day = report["finished_at"][:10]
    out = [f"<!-- {MARKER} -->",
           f"### {_md(report['heading'])}", "",
           f"**{_md(over['banner_text'])}**", "",
           f"Ran by {_md(report['actor'])} on {day}. Run `{report['run']}`.", ""]
    if not report["scenarios"]:
        out += ["**Scenarios**", "", "No results. No scenario was recorded.", ""]
    for tool in report["tools"]:
        tail = _run_text(_run_for(report, tool))
        out += [f"**Scenarios: `{tool}`**" + (f" {tail}" if tail else ""), "",
                "| Scenario | Status | Expected | Reason | Target | Evidence |",
                "|---|---|---|---|---|---|"]
        for s in report["scenarios"]:
            if s["tool"] != tool:
                continue
            reason = f"`{_code(s['reason_code'])}`" if s["reason_code"] else "none"
            link = f"[{_escape(s['result_file'])}](evidence/{s['result_file']})" if s["result_file"] else "none"
            note = f": {_md(s['note'])}" if s.get("note") else ""
            out.append(f"| {_md(s['name'])} | `{s['status']}` | {_mark(s)}{note} | {reason} | "
                       f"{_md(_target_text(s['target']))} | {link} |")
        out.append("")
    out += ["**Findings**", ""]
    if report["findings"]:
        out += ["| ID | State | Severity | Title | Evidence | Anchors |", "|---|---|---|---|---|---|"]
        for f in report["findings"]:
            links = ", ".join(f"[{_escape(p)}](evidence/{p})" for p in f["evidence_files"]) or "none"
            anchors = ", ".join(f"`{_code(a)}`" for a in f["anchors"]) or "none"
            out.append(f"| {_md(f['id'])} | `{f['state']}` | {f['severity']} | {_md(f['title'])} | "
                       f"{links} | {anchors} |")
    else:
        out.append("No findings recorded.")
    out.append("")
    out += ["**Not run**", ""]
    if report["not_run"]:
        out += [f"- {_md(n['item'])}: {_md(n['reason'])}" for n in report["not_run"]]
    else:
        out.append("Nothing recorded as not run.")
    out += ["", "**Limits and disclaimers**", ""]
    out += [f"- {_md(line)}" for line in report["limits"]]
    approvals = report["approvals"]
    out += ["- Approvals recorded: " + (", ".join(
        f"`{_code(a['kind'])}` ({'placeholder' if a['placeholder'] else 'reference only'})"
        for a in approvals) if approvals else "none") + "."]
    out += ["", "**Remaining**", ""]
    out += [f"- [ ] {_md(_remaining_text(t))}" for t in report["remaining"]] or ["Nothing recorded."]
    ev = report["evidence"]
    out += ["", f"Evidence: {len(ev['files'])} file(s). Evidence digest `{ev['digest']}`.", "",
            f"Report digest `{report['report_digest']}`", ""]
    return "\n".join(out)


# ------------------------------------------------------------------- writing

def _own(path, directory, mode):
    try:
        os.chmod(path, mode)
    except OSError:
        pass


def _mkdir(path):
    """Create a directory with mode 0700. Never change an existing directory."""
    if os.path.lexists(path):
        info = os.lstat(path)
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
            raise ReportError("output path is not a plain directory")
        return
    os.makedirs(path, mode=0o700)
    _own(path, True, 0o700)


def _check_stale(out, keep):
    """Refuse a leftover evidence file that this run does not write."""
    root = os.path.join(out, "evidence")
    if not os.path.lexists(root):
        return
    info = os.lstat(root)
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
        raise ReportError("output evidence path is not a plain directory")
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        for name in dirnames + filenames:
            if os.path.islink(os.path.join(dirpath, name)):
                raise ReportError("output evidence directory holds a symbolic link")
        for name in filenames:
            rel = os.path.relpath(os.path.join(dirpath, name), root).replace(os.sep, "/")
            if rel not in keep:
                raise ReportError(
                    f"stale evidence file in the output directory: {rel}; remove it first")


def _atomic(path, data):
    directory = os.path.dirname(path)
    fd, temp = tempfile.mkstemp(dir=directory, prefix=".tmp-")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temp, 0o600)
        os.replace(temp, path)
    except BaseException:
        try:
            os.unlink(temp)
        except OSError:
            pass
        raise


def _owned(path, needle):
    if not os.path.lexists(path):
        return True
    if os.path.islink(path):
        return False
    with open(path, "rb") as handle:
        return needle in handle.read(MAX_FILE)


def write_report(report, evidence, out_dir):
    """Render first, then write. Nothing is written if any step fails."""
    formats = ("md", "json")
    renders = {"json": render_json(report), "md": render_md(report)}
    out = os.path.abspath(out_dir)
    for fmt in formats:
        path = os.path.join(out, f"report.{fmt}")
        needle = KIND.encode() if fmt == "json" else MARKER.encode()
        if not _owned(path, needle):
            raise ReportError(f"refusing to overwrite a file this tool did not write: report.{fmt}")
    _check_stale(out, set(evidence))
    _mkdir(out)
    for fmt in formats:
        _atomic(os.path.join(out, f"report.{fmt}"), renders[fmt].encode("utf-8"))
    if evidence:
        root = os.path.join(out, "evidence")
        _mkdir(root)
        for rel, data in evidence.items():
            target = os.path.join(root, *rel.split("/"))
            _mkdir(os.path.dirname(target))
            _atomic(target, data)
    return [os.path.join(out, f"report.{fmt}") for fmt in formats]


# ----------------------------------------------------------------------- CLI

def run(run_dir, out_dir):
    base = os.path.realpath(run_dir)
    out = os.path.realpath(out_dir)
    if out == base or out.startswith(base + os.sep) or base.startswith(out + os.sep):
        raise ReportError("--out and --run-dir must not contain each other")
    manifest, evidence = load_bundle(run_dir)
    report = build_report(manifest, evidence)
    return write_report(report, evidence, out_dir)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Write a run report from a run bundle.")
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    try:
        written = run(args.run_dir, args.out)
    except (ReportError, OSError, RecursionError) as error:
        print(f"run_report: refused: {error}", file=sys.stderr)
        return 2
    for path in written:
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
