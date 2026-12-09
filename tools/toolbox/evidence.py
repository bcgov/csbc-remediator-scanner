"""Write a run bundle that tools/run_report.py can render.

Layout:

    manifest.json                    run_report manifest (schema version 1)
    evidence/<tool>-normalized.json  bounded normalized records (untrusted data)
    evidence/<tool>-run.json         run facts: argv, exit code, byte counts, raw SHA-256
    evidence/evidence-index.json     SHA-256 and byte count of the other evidence files

A tool signal is `inconclusive` or `blocked`. It is never `confirmed`, and a
finding made here is always a `candidate`. The raw tool output is not stored in
the bundle. Its SHA-256 and byte count are recorded in the run file.
"""

from __future__ import annotations

import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil

from .. import run_report
from .errors import EvidenceError, clean_text, looks_secret
from .runner import ExecResult, RunPlan
from .scope import PLACEHOLDER_LABEL, ApprovedScope

TOOL_STATUSES = ("inconclusive", "blocked")  # a tool signal is never confirmed
MAX_FINDINGS = 100
INDEX_NAME = "evidence/evidence-index.json"
APP = "csbc-toolbox-lab"
ACTOR = "csbc-toolbox"
# The same patterns as the report, so a command the report would refuse is left out here.
_COMMAND = run_report._COMMAND
_ANCHOR = run_report._ANCHOR
_TITLE_KEEP = re.compile(r"[^A-Za-z0-9 ._()/:-]")


def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


def _dump(value):
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=True) + "\n").encode("ascii")


def host_hash(run_id, host):
    """A short run-salted hash of a host, used in anchors instead of the address."""
    return "h-" + sha256_hex(f"{run_id}|{host}".encode("utf-8"))[:12]


def target_token(run_id, host):
    """The run-salted token that stands for a host or an address in every evidence file."""
    return "target-" + host_hash(run_id, str(host).lower())[2:]


_IPV4_TEXT = re.compile(r"(?<![0-9.])(?:\d{1,3}\.){3}\d{1,3}(?![0-9])")
_IPV6_TEXT = re.compile(r"(?<![0-9A-Fa-f:])(?:[0-9A-Fa-f]{0,4}:){2,7}[0-9A-Fa-f]{0,4}"
                        r"(?:\.\d{1,3}){0,3}(?![0-9A-Fa-f:])")
_INTERNAL_NAME = re.compile(
    r"(?i)(?<![A-Za-z0-9-])(?:[a-z0-9_](?:[a-z0-9_-]{0,61}[a-z0-9_])?\.)+"
    r"(?:internal|local|localhost|corp|lan|home|intranet|private)(?![A-Za-z0-9-])")
_URL_HOST = re.compile(r"^([A-Za-z][A-Za-z0-9+.-]*://)(\[[^\]]*\]|[^/?#:@\s]*)((?::\d{1,5})?)(.*)$", re.DOTALL)
ADDRESS_MARK = "[address]"
HOST_MARK = "[host]"


def _valid_ip(text):
    try:
        ipaddress.ip_address(text)
    except ValueError:
        return False
    return text != "::"


def holds_address(text):
    """True if the text holds an IPv4 or IPv6 address (any kind) or an internal host name."""
    if any(_valid_ip(m) for m in _IPV4_TEXT.findall(text)):
        return True
    if any(_valid_ip(m) for m in _IPV6_TEXT.findall(text)):
        return True
    return _INTERNAL_NAME.search(text) is not None


def _redact_residual(text):
    text = _IPV4_TEXT.sub(lambda m: ADDRESS_MARK if _valid_ip(m.group(0)) else m.group(0), text)
    text = _IPV6_TEXT.sub(lambda m: ADDRESS_MARK if _valid_ip(m.group(0)) else m.group(0), text)
    return _INTERNAL_NAME.sub(HOST_MARK, text)


def _url_with_token(run_id, text):
    match = _URL_HOST.match(text)
    if match is None:
        return None
    scheme, host, port, rest = match.groups()
    bare = host[1:-1] if host.startswith("[") else host
    return f"{scheme}{target_token(run_id, bare)}{port}{rest}"


def anonymize_records(value, scope):
    """Return a copy of the records with every address, host name and URI host replaced.

    Known hosts (the approved host, every `address`, `hostnames` entry, URI host
    and site name) become `target-<hash>` tokens. Any other address or internal
    name left in a text leaf becomes `[address]` or `[host]`. Port and path are
    kept. An evidence file never holds an address.
    """
    run_id = scope.run_id
    known = {str(scope.host).lower()}
    if scope.url is not None:
        known.add(str(scope.url["host"]).lower())

    def collect(node):
        if isinstance(node, dict):
            for key, item in node.items():
                if key == "address" and isinstance(item, str):
                    known.add(item.lower())
                elif key == "hostnames" and isinstance(item, list):
                    known.update(h.lower() for h in item if isinstance(h, str))
                elif key in ("uri", "site") and isinstance(item, str):
                    match = _URL_HOST.match(item)
                    bare = (match.group(2) if match else item).strip("[]")
                    if bare:
                        known.add(bare.lower())
                collect(item)
        elif isinstance(node, list):
            for item in node:
                collect(item)

    collect(value)
    ordered = sorted((k for k in known if k), key=len, reverse=True)

    def text_leaf(text):
        replaced = _url_with_token(run_id, text)
        if replaced is not None:
            text = replaced
        for host in ordered:
            text = re.sub(r"(?i)(?<![A-Za-z0-9.-])" + re.escape(host) + r"(?![A-Za-z0-9-])",
                          target_token(run_id, host), text)
        return _redact_residual(text)

    def walk(node, key=None):
        if isinstance(node, str):
            if key == "address":
                return target_token(run_id, node)
            return text_leaf(node)
        if isinstance(node, list):
            return [walk(item) for item in node]
        if isinstance(node, dict):
            return {k: walk(v, k) for k, v in node.items()}
        return node

    return walk(value)


def render_command(plan, template):
    """The catalog template with placeholder names. It never holds a target value."""
    if template:
        return list(template)
    return [plan.argv[0], "{arguments_withheld}"]


def _time_text(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def _scrub(value):
    """Replace any credential-looking string leaf. Untrusted text can hold one."""
    if isinstance(value, str):
        return "[redacted]" if looks_secret(value) else value
    if isinstance(value, list):
        return [_scrub(v) for v in value]
    if isinstance(value, dict):
        return {k: _scrub(v) for k, v in value.items()}
    return value


def _classify(exec_result: ExecResult, parsed):
    if parsed.get("status") == "unavailable":
        return "blocked", "parser_unavailable"
    if exec_result.timed_out:
        return "blocked", "timed_out"
    if exec_result.status != "completed":
        return "blocked", "run_failed"
    if exec_result.truncated:
        return "blocked", "output_truncated"
    return "inconclusive", "candidate_signals" if parsed["signals"] else "no_signals"


def _title(text, fallback):
    text = _TITLE_KEEP.sub("", text or "").strip()[:100]
    return _redact_residual(text) if text and not looks_secret(text) else fallback


def _findings(parsed, normalized_path, generic, run_id):
    items = []
    if parsed.get("status") == "unavailable":
        return items, 0
    signals = parsed["signals"]
    for number, signal in enumerate(signals[:MAX_FINDINGS], start=1):
        if signal["kind"] == "script_output":
            title = f"Script {signal['script_id']} output on port {signal['port']}"
            anchors = [f"port:{host_hash(run_id, signal['address'])}:{signal['port']}"]
        else:
            title = "Candidate alert signal" if generic else _title(
                signal.get("name"), f"Candidate alert {signal.get('plugin_id') or number}")
            anchors = []
            for instance in signal.get("instances", [])[:1]:
                match = re.match(r"^https?://([^/?#]+)(/[^?#]*)?", instance["uri"])
                if match:
                    path = match.group(2) or "/"
                    anchors.append(f"route:{host_hash(run_id, match.group(1).lower())}:"
                                   f"p-{sha256_hex(path.encode('utf-8'))[:8]}")
        items.append({"id": f"sig-{number:03d}", "state": "candidate",
                      "severity": "not recorded", "title": title,
                      "evidence_files": [normalized_path],
                      "anchors": [a for a in anchors if _ANCHOR.fullmatch(a)]})
    return items, max(0, len(signals) - MAX_FINDINGS)


def build_manifest(tool_id, scope, plan, exec_result, parsed, normalized_path,
                   started, finished, status, reason, generic_titles=False, template=None):
    if status not in TOOL_STATUSES:
        raise EvidenceError("a tool signal must be inconclusive or blocked")
    findings, omitted = (_findings(parsed, normalized_path, generic_titles, scope.run_id)
                         if status == "inconclusive" else ([], 0))
    not_run = [{"item": "Corroboration of candidate signals",
                "reason": "No second source ran. A tool signal stays a candidate."}]
    if status == "blocked":
        not_run.append({"item": f"{tool_id} result",
                        "reason": f"The run gave no usable result ({reason})."})
    if omitted:
        not_run.append({"item": "Candidate signals above the cap",
                        "reason": f"{omitted} signals are not listed as candidates; see the normalized file."})
    note = ("Candidate signals only. Not a finding." if status == "inconclusive"
            else "No usable result.")
    command = " ".join(render_command(plan, template))
    run_entry = {"tool": tool_id}
    if _COMMAND.fullmatch(command) and not looks_secret(command):
        run_entry["command"] = command
    if isinstance(exec_result.returncode, int) and -255 <= exec_result.returncode <= 255:
        run_entry["exit_code"] = exec_result.returncode
    token = target_token(scope.run_id, scope.host if scope.url is None else scope.url["host"])
    target = token if scope.url is None else f"{scope.url['scheme']}://{token}:{scope.url['port']}"
    return {
        "schema_version": 1, "app": APP, "run": scope.run_id,
        "revision": run_report.NOT_RECORDED, "actor": ACTOR,
        "started_at": _time_text(started), "finished_at": _time_text(finished),
        "scenarios": [{"tool": tool_id, "name": "run", "status": status,
                       "expected": status, "reason_code": reason,
                       "result_file": normalized_path, "note": note, "target": target}],
        "not_run": not_run, "findings": findings,
        "approvals": [{"kind": k, "placeholder": scope.placeholder} for k in scope.approvals],
        "remaining": ["Owner review of every candidate signal.",
                      "Second-source corroboration before any finding."],
        "evidence": [INDEX_NAME, f"evidence/{tool_id}-run.json"],
        "tool_runs": [run_entry],
    }


def write_bundle(out_dir, *, tool_id, scope: ApprovedScope, plan: RunPlan,
                 exec_result: ExecResult, raw: bytes, parsed, started, finished, template=None):
    """Write and verify a run bundle. Return the manifest path.

    On any fault the files written here are removed and EvidenceError is raised.
    """
    out = Path(out_dir)
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise EvidenceError("the output directory must not exist or must be empty")
    status, reason = _classify(exec_result, parsed)
    normalized_path = f"evidence/{tool_id}-normalized.json"
    normalized = _scrub({
        "schema": 1, "kind": "csbc-remediator-scanner.toolbox.normalized", "tool": tool_id,
        "run_id": scope.run_id, "status": status, "expected": status,
        "reason_code": reason, "parser_id": parsed.get("parser_id"),
        "classification": "candidate_signals_only",
        "approval": {"placeholder": scope.placeholder, "approver": scope.approver,
                     "labels": scope.labels, "kinds": list(scope.approvals)},
        "records": anonymize_records(parsed, scope),
    })
    if holds_address(json.dumps(normalized)):
        raise EvidenceError("the evidence still holds an address after redaction")
    if looks_secret(json.dumps(normalized)):
        normalized["records"] = {"status": "unavailable",
                                 "reason": "content withheld: credential-like text"}
        parsed = normalized["records"]
        status, reason = "blocked", "content_withheld"
        normalized.update(status=status, expected=status, reason_code=reason)
    run_doc = {
        "schema": 1, "kind": "csbc-remediator-scanner.toolbox.run", "tool": tool_id,
        "run_id": scope.run_id, "argv": render_command(plan, template),
        "image_ref": plan.image_ref, "run_status": exec_result.status,
        "returncode": exec_result.returncode, "timed_out": exec_result.timed_out,
        "truncated": exec_result.truncated, "stdout_bytes": exec_result.stdout_bytes,
        "stderr_bytes": exec_result.stderr_bytes, "stderr_tail": exec_result.stderr_tail, "raw_bytes": len(raw),
        "raw_sha256": sha256_hex(raw),
        "limits": {"timeout_s": plan.timeout_s, "max_output_bytes": plan.max_output_bytes},
        "measured": {"packets": "unavailable", "requests": "unavailable"},
        "placeholder_label": PLACEHOLDER_LABEL if scope.placeholder else None,
    }
    files = {normalized_path: _dump(normalized), f"evidence/{tool_id}-run.json": _dump(run_doc)}
    files[INDEX_NAME] = _dump({
        "schema": 1, "algorithm": "sha256",
        "files": {p: {"sha256": sha256_hex(b), "bytes": len(b)} for p, b in sorted(files.items())},
    })

    manifest = None
    for generic in (False, True):
        candidate = build_manifest(tool_id, scope, plan, exec_result, parsed, normalized_path,
                                   started, finished, status, reason, generic_titles=generic, template=template)
        try:
            run_report.validate_manifest(candidate)
        except run_report.ReportError:
            continue
        manifest = candidate
        break
    if manifest is None:
        raise EvidenceError("the manifest does not pass the run report schema")
    files["manifest.json"] = _dump(manifest)

    created_root = not out.exists()
    try:
        (out / "evidence").mkdir(parents=True, exist_ok=True, mode=0o755)
        for rel, data in files.items():
            with open(out / rel, "xb") as handle:
                handle.write(data)
            os.chmod(out / rel, 0o644)
        try:
            run_report.load_bundle(out)
        except run_report.ReportError as error:
            raise EvidenceError(f"the bundle fails the run report check: {error}") from None
        verify_bundle(out)
    except BaseException:
        if created_root:
            shutil.rmtree(out, ignore_errors=True)
        else:
            shutil.rmtree(out / "evidence", ignore_errors=True)
            (out / "manifest.json").unlink(missing_ok=True)
        raise
    return out / "manifest.json"


def verify_bundle(bundle_dir):
    """Recompute SHA-256 and byte counts. Raise EvidenceError on any difference."""
    base = Path(bundle_dir)
    try:
        index = json.loads((base / INDEX_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise EvidenceError("the evidence index is missing or invalid") from None
    listed = index.get("files") if isinstance(index, dict) else None
    if index.get("algorithm") != "sha256" or not isinstance(listed, dict) or not listed:
        raise EvidenceError("the evidence index is invalid")
    for rel, entry in listed.items():
        if not re.fullmatch(r"evidence/[A-Za-z0-9_.-]{1,100}\.json", rel) or not isinstance(entry, dict):
            raise EvidenceError("the evidence index names an invalid path")
        path = base / rel
        if path.is_symlink() or not path.is_file():
            raise EvidenceError(f"evidence file missing: {rel}")
        data = path.read_bytes()
        if len(data) != entry.get("bytes") or sha256_hex(data) != entry.get("sha256"):
            raise EvidenceError(f"evidence file changed: {rel}")
    on_disk = {p.relative_to(base).as_posix() for p in (base / "evidence").glob("*")}
    if on_disk - set(listed) - {INDEX_NAME}:
        raise EvidenceError("an evidence file is not in the index")
    return True
