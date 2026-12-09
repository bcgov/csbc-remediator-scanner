#!/usr/bin/env python3
"""Development-only, bounded run records. This is not a workflow scheduler."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import stat
import sys
import uuid

if __package__:
    from .engine import Engine, Invocation, STAGES
else:
    from engine import Engine, Invocation, STAGES


MAX_INPUT = 65536
MAX_EVENT = 8192
MAX_TEXT = 256
MAX_REFERENCE = 512
MAX_HTTP_FRAGMENT = 2048
MAX_HTTP_HEADERS = 32
HTTP_METHODS = {"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"}
HTTP_VERSIONS = {"1.0", "1.1", "2", "3"}
HTTP_HEADER_VALUES = {
    "content-type": {"application/json", "application/problem+json", "text/html",
                     "text/plain", "application/xml", "text/xml",
                     "application/octet-stream", "multipart/form-data",
                     "application/x-www-form-urlencoded"},
    "content-encoding": {"gzip", "br", "deflate", "identity"},
    "x-content-type-options": {"nosniff"},
    "x-frame-options": {"deny", "sameorigin"},
    "referrer-policy": {"no-referrer", "same-origin", "strict-origin",
                        "strict-origin-when-cross-origin", "origin", "unsafe-url",
                        "no-referrer-when-downgrade", "origin-when-cross-origin"},
}
STATUSES = {"started", "completed", "failed", "blocked", "not-tested", "partial"}
FIELDS = {"kind", "stage", "status", "tool", "summary", "parameters",
          "target_ref", "scope_ref", "owner_approval", "evidence", "limits",
          "error", "request_fragment", "response_fragment", "assessment", "exchange"}
PARAMETERS = {"method", "timeout_seconds", "request_limit", "attempt", "mode",
              "action", "route_ref"}
SENSITIVE = re.compile(
    r"authorization|cookie|token|password|secret|credential|api.?key|private.?key",
    re.I,
)


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def redact(value, limit=MAX_TEXT):
    """Defence in depth for reviewed summaries, not a general-purpose DLP filter."""
    if not isinstance(value, str):
        raise ValueError("record text must be a string")
    # Redact before truncation, including incomplete/multiline key material.
    value = re.sub(r"-----BEGIN [\s\S]*", "[redacted key material]", value)
    value = re.sub(
        r"(?im)\b(?:authorization|cookie|set-cookie)\s*:[^\r\n]*",
        "[redacted header]", value,
    )
    value = re.sub(r"(?i)\b(?:bearer|basic)\s+\S+", "[redacted]", value)
    value = re.sub(
        r"""(?ix)\b(?:password|passwd|secret|access_token|refresh_token|id_token|
        api[_-]?key|private[_-]?key|client_secret|token)\b["']?\s*[:=]\s*
        (?:"[^"]*"|'[^']*'|[^\s,;}]+)""",
        "[redacted]", value,
    )
    value = re.sub(r"\beyJ[\w-]*\.eyJ[\w-]*\.[\w-]+\b", "[redacted JWT]", value)
    value = re.sub(r"https?://[^\s<>]+", "[url omitted]", value, flags=re.I)
    value = re.sub(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b", "[personal data]", value)
    value = re.sub(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", "[address omitted]", value)
    value = re.sub(r"\b\d[\d ()+-]{7,}\d\b", "[number omitted]", value)
    value = re.sub(r"[A-Za-z0-9_+/=-]{24,}", "[opaque value omitted]", value)
    value = " ".join(value.split())
    return value if len(value) <= limit else value[:limit - 14] + "...[truncated]"


def reference(value):
    """Use reviewed local record IDs/paths, never live URLs or query strings."""
    if not isinstance(value, str) or not 0 < len(value) <= MAX_REFERENCE:
        raise ValueError("reference must be a short local ID or relative path")
    if not re.fullmatch(r"[A-Za-z0-9_./-]+", value):
        raise ValueError("reference must not contain URLs, queries or user data")
    if any(part in {"", ".", ".."} for part in value.split("/")):
        raise ValueError("reference must stay relative")
    if value.startswith(("pipeline/", "knowledge/", "ops/", "evaluation/", "tools/")):
        return value
    if len(value) > 200:
        raise ValueError("local identifier exceeds limit")
    return redact(value, 200)


def structured_http_fragment(value, direction):
    """Retain only closed-vocabulary protocol/header values; omit all bodies."""
    if not isinstance(value, dict) or len(value) > 16:
        raise ValueError("HTTP metadata must be a bounded object")
    result = {"headers": {}, "body": "[omitted]", "route": "[omitted]"}
    permitted = {"headers", "version", "method" if direction == "request" else "status"}
    omitted = bool(set(value) - permitted)
    if "version" in value:
        if not isinstance(value["version"], str) or value["version"] not in HTTP_VERSIONS:
            raise ValueError("invalid HTTP version")
        result["version"] = value["version"]
    field = "method" if direction == "request" else "status"
    protocol = value.get(field)
    if field == "method":
        if not isinstance(protocol, str) or protocol not in HTTP_METHODS:
            raise ValueError("invalid HTTP request method")
    elif type(protocol) is not int or not 100 <= protocol <= 599:
        raise ValueError("invalid HTTP response status")
    result[field] = protocol
    headers = value.get("headers", {})
    if not isinstance(headers, dict) or len(headers) > MAX_HTTP_HEADERS:
        raise ValueError("HTTP headers exceed shape or count limit")
    seen = set()
    duplicates = set()
    for name, text in headers.items():
        if not isinstance(name, str) or len(name) > 64:
            omitted = True
            continue
        key = name.lower()
        if key in seen:
            duplicates.add(key)
        seen.add(key)
        if key not in HTTP_HEADER_VALUES or not isinstance(text, str) or len(text) > 256:
            omitted = True
            continue
        if any(ord(char) < 32 or ord(char) > 126 for char in text):
            omitted = True
            continue
        # Content-type parameters may contain boundary secrets; never retain them.
        candidate = text.strip().lower()
        if key == "content-type" and ";" in candidate:
            candidate = candidate.split(";", 1)[0].strip()
            omitted = True
        if candidate not in HTTP_HEADER_VALUES[key]:
            omitted = True
            continue
        result["headers"][key] = candidate
    for key in duplicates:
        result["headers"].pop(key, None)
        omitted = True
    if omitted:
        result["omitted"] = True
    if len(json.dumps(result).encode("utf-8")) > MAX_HTTP_FRAGMENT:
        raise ValueError("HTTP fragment exceeds output limit")
    return result


def http_fragment(value, direction=None):
    """Legacy text stays protocol-only; structured input uses an allowlist."""
    if isinstance(value, dict):
        if direction not in {"request", "response"}:
            raise ValueError("structured HTTP fragment requires direction")
        return structured_http_fragment(value, direction)
    if not isinstance(value, str):
        raise ValueError("HTTP fragment must be text")
    if len(value) > MAX_INPUT:
        raise ValueError("HTTP fragment exceeds input limit")
    first = value.split("\n", 1)[0].strip()
    status = re.match(r"^HTTP/(?:1\.[01]|2|3)\s+([1-5][0-9]{2})(?:\s|$)", first)
    request = re.match(r"^(GET|HEAD|POST|PUT|PATCH|DELETE|OPTIONS)\s+\S+\s+HTTP/", first)
    if status:
        return f"HTTP status {status.group(1)}; headers and body omitted"
    if request:
        return f"{request.group(1)} [route omitted]; headers and body omitted"
    return "[fragment omitted: no permitted protocol metadata]"


def exchange_metadata(value):
    fields = {"id", "phase", "duration_ms", "request_bytes", "response_bytes",
              "attempt", "error_class"}
    if (not isinstance(value, dict) or set(value) - fields
            or not {"id", "phase"} <= set(value)
            or not isinstance(value["id"], str)
            or not re.fullmatch(r"[a-f0-9]{32}", value["id"])
            or not isinstance(value["phase"], str)
            or value["phase"] not in {"request", "response", "transport-error"}):
        raise ValueError("invalid HTTP exchange metadata")
    result = {"id": value["id"], "phase": value["phase"]}
    for field in ("duration_ms", "request_bytes", "response_bytes", "attempt"):
        if field in value:
            if type(value[field]) is not int or not 0 <= value[field] <= 1_000_000_000:
                raise ValueError("HTTP exchange measurement exceeds limit")
            result[field] = value[field]
    if "error_class" in value:
        if (not isinstance(value["error_class"], str) or value["error_class"] not in {
                "timeout", "dns", "tls", "connection", "protocol", "not-classified"}):
            raise ValueError("invalid transport error class")
        result["error_class"] = value["error_class"]
    if "error_class" in result and result["phase"] != "transport-error":
        raise ValueError("transport error class needs transport-error phase")
    return result


def event_payload(data):
    if not isinstance(data, dict) or set(data) - FIELDS:
        raise ValueError("unknown event fields")
    if not isinstance(data.get("kind"), str) or data["kind"] not in {
        "decision", "action", "tool", "lifecycle"
    }:
        raise ValueError("invalid event kind")
    if (not isinstance(data.get("stage"), str) or data["stage"] not in STAGES
            or not isinstance(data.get("status"), str) or data["status"] not in STATUSES):
        raise ValueError("invalid stage or status")
    event = {key: data[key] for key in ("kind", "stage", "status")}
    if "exchange" in data:
        event["exchange"] = exchange_metadata(data["exchange"])
    if "assessment" in data:
        assessment = data["assessment"]
        if (not isinstance(assessment, dict)
                or set(assessment) != {"app_id", "assessment_run_id", "context"}
                or not isinstance(assessment["app_id"], str)
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", assessment["app_id"])
                or not isinstance(assessment["assessment_run_id"], str)
                or not re.fullmatch(r"[a-f0-9]{32}", assessment["assessment_run_id"])):
            raise ValueError("invalid assessment labels")
        context = reference(assessment["context"])
        prefix = (f"pipeline/00_discover/output/{assessment['app_id']}/"
                  f"{assessment['assessment_run_id']}/")
        if not context.startswith(prefix) or not re.fullmatch(
                r"r(?:000[1-9]|00[1-9][0-9]|0[1-9][0-9]{2}|[1-9][0-9]{3})/brief\.md",
                context[len(prefix):]):
            raise ValueError("assessment context labels mismatch")
        event["assessment"] = {**assessment, "context": context}
    for key in ("summary", "limits", "error"):
        event[key] = redact(data.get(key, ""))
    for key in ("tool", "target_ref", "scope_ref"):
        event[key] = reference(data.get(key, "unrecorded"))
    parameters = data.get("parameters", {})
    if not isinstance(parameters, dict) or len(parameters) > 16:
        raise ValueError("parameters must be a bounded object")
    event["parameters"] = {}
    for key, value in parameters.items():
        if not isinstance(key, str) or len(key) > 64:
            raise ValueError("invalid parameter name")
        if SENSITIVE.search(key) or key not in PARAMETERS:
            # Unknown keys can themselves contain personal data.
            event["parameters"]["omitted"] = True
        elif key in {"timeout_seconds", "request_limit", "attempt"}:
            if type(value) is not int or not 0 <= value <= 1_000_000:
                raise ValueError("numeric parameters must be bounded non-negative integers")
            event["parameters"][key] = value
        elif key == "method":
            if not isinstance(value, str) or value not in {
                "GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"
            }:
                raise ValueError("invalid HTTP method metadata")
            event["parameters"][key] = value
        else:
            event["parameters"][key] = reference(value)
    approval = data.get("owner_approval", {"status": "pending"})
    if not isinstance(approval, dict) or set(approval) - {"status", "reference"}:
        raise ValueError("invalid owner approval record")
    if not isinstance(approval.get("status"), str) or approval["status"] not in {
        "pending", "approved", "rejected"
    }:
        raise ValueError("invalid owner approval status")
    event["owner_approval"] = {"status": approval["status"]}
    if approval["status"] != "pending" and not approval.get("reference"):
        raise ValueError("owner decision requires an explicit source reference")
    if approval.get("reference"):
        event["owner_approval"]["reference"] = reference(approval["reference"])
    evidence = data.get("evidence", [])
    if not isinstance(evidence, list) or len(evidence) > 8:
        raise ValueError("evidence must be a bounded list")
    event["evidence"] = []
    for item in evidence:
        if not isinstance(item, dict) or set(item) - {"reference", "sha256", "bytes"}:
            raise ValueError("invalid evidence metadata")
        entry = {"reference": reference(item.get("reference"))}
        if "sha256" in item:
            if not isinstance(item["sha256"], str) or not re.fullmatch("[a-f0-9]{64}", item["sha256"]):
                raise ValueError("invalid evidence digest")
            entry["sha256"] = item["sha256"]
        if "bytes" in item:
            if type(item["bytes"]) is not int or not 0 <= item["bytes"] <= 1_000_000_000:
                raise ValueError("invalid evidence size")
            entry["bytes"] = item["bytes"]
        event["evidence"].append(entry)
    for key in ("request_fragment", "response_fragment"):
        if key in data:
            event[key] = http_fragment(
                data[key], "request" if key == "request_fragment" else "response")
    return event


def write_record(path, data, *, create=False):
    encoded = (json.dumps(data, ensure_ascii=True, separators=(",", ":")) + "\n").encode()
    if len(encoded) > MAX_EVENT:
        raise ValueError("record exceeds output limit")
    flags = os.O_WRONLY | (os.O_CREAT | os.O_EXCL if create else os.O_APPEND)
    flags |= getattr(os, "O_NOFOLLOW", 0)
    if path.is_symlink():
        raise OSError("refusing symbolic-link record")
    fd = os.open(path, flags, 0o600)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077:
            raise OSError("record must be a private regular file")
        if os.write(fd, encoded) != len(encoded):
            raise OSError("incomplete record write")
        os.fsync(fd)
    finally:
        os.close(fd)


class RunRecord:
    def __init__(self, directory):
        self.directory = Path(directory)
        if self.directory.is_symlink() or self.directory.parent.is_symlink():
            raise OSError("refusing symbolic-link run directory")
        if not re.fullmatch(r"[a-f0-9]{32}", self.directory.name):
            raise ValueError("invalid run ID")
        self.run_id = self.directory.name
        context_path = self.directory / "context.json"
        if context_path.is_symlink():
            raise OSError("refusing symbolic-link context")
        info = context_path.stat()
        if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077:
            raise OSError("context must be a private regular file")
        if info.st_size > MAX_EVENT:
            raise ValueError("run context exceeds limit")
        context = json.loads(context_path.read_text(encoding="utf-8"))
        if (not isinstance(context, dict) or context.get("run_id") != self.run_id
                or context.get("schema_version") != 1):
            raise ValueError("run context identity mismatch")

    @classmethod
    def create(cls, root, provider):
        provider = reference(provider)
        root = Path(root)
        if root.is_symlink():
            raise OSError("refusing symbolic-link run root")
        root.mkdir(parents=True, exist_ok=True, mode=0o700)
        directory = root / uuid.uuid4().hex
        directory.mkdir(mode=0o700)
        write_record(directory / "context.json", {
            "schema_version": 1, "run_id": directory.name, "created_at": timestamp(),
            "provider": provider, "owner_approval": {"status": "pending"},
            "scope_ref": "unrecorded", "target_ref": "unrecorded",
        }, create=True)
        write_record(directory / "events.jsonl", {
            "schema_version": 1, "run_id": directory.name, "timestamp": timestamp(),
            **event_payload({
                "kind": "lifecycle", "stage": "launcher", "status": "started",
                "tool": "agentic.py", "summary": "Provider session created; scope not established.",
                "limits": "No assessment or action is authorized by this record.",
            }),
        }, create=True)
        return cls(directory)

    def append(self, data):
        event = event_payload(data)
        event.update(schema_version=1, run_id=self.run_id, timestamp=timestamp())
        write_record(self.directory / "events.jsonl", event)

    def append_http(self, data):
        """Record caller-supplied reviewed HTTP metadata, never perform a request."""
        if not isinstance(data, dict) or data.get("kind") != "tool":
            raise ValueError("HTTP hook requires a tool event")
        exchange = exchange_metadata(data.get("exchange"))
        phase = exchange["phase"]
        if phase == "request":
            if data.get("status") != "started" or not isinstance(data.get("request_fragment"), dict):
                raise ValueError("request hook requires started request metadata")
            if "response_fragment" in data:
                raise ValueError("request hook cannot contain response metadata")
        elif phase == "response":
            if data.get("status") != "completed" or not isinstance(data.get("response_fragment"), dict):
                raise ValueError("response hook requires completed response metadata")
        elif data.get("status") != "failed" or "response_fragment" in data:
            raise ValueError("transport failure must not invent an HTTP response")
        self.append(data)

    def environment(self):
        return {"CSBC_RUN_DIR": str(self.directory), "CSBC_RUN_ID": self.run_id}


def inherited_run_context():
    directory = os.environ.get("CSBC_RUN_DIR")
    if not directory:
        raise ValueError("logging requires a launcher run context")
    run = RunRecord(directory)
    if os.environ.get("CSBC_RUN_ID") != run.run_id:
        raise ValueError("environment run identity mismatch")
    event = {
        "target_ref": os.environ.get("CSBC_TARGET_REF", "unrecorded"),
        "scope_ref": os.environ.get("CSBC_SCOPE_REF", "unrecorded"),
    }
    labels = {key: os.environ.get(name) for key, name in (
        ("app_id", "CSBC_APP_ID"),
        ("assessment_run_id", "CSBC_ASSESSMENT_RUN_ID"),
        ("context", "CSBC_ASSESSMENT_CONTEXT"),
    )}
    if any(value is not None for value in labels.values()):
        event["assessment"] = labels
    return run, event


def script_event(tool, status):
    run, event = inherited_run_context()
    stage = os.environ.get("CSBC_STAGE", "launcher")
    call = Invocation(
        tool, stage, event["target_ref"], event["scope_ref"],
        assessment=event.get("assessment"),
    )
    engine = Engine(run)
    if status == "started":
        engine.start(call)
        return
    engine.validate(call)
    event.update({
        "kind": "tool", "stage": stage,
        "status": status, "tool": tool,
        "summary": "Script entry point reported this state; output was not captured.",
        "limits": "Approval is not inferred. Internal commands and responses are not instrumented.",
    })
    run.append(event)


def stage_event(stage, status, evidence):
    """Observe an explicitly selected stage; never select or advance it."""
    if (not isinstance(stage, str) or stage not in STAGES - {"launcher"}
            or not isinstance(status, str)
            or status not in {"started", "completed", "failed", "blocked"}):
        raise ValueError("invalid stage lifecycle metadata")
    if not isinstance(evidence, list) or len(evidence) > 8:
        raise ValueError("stage evidence must be a bounded list")
    run, event = inherited_run_context()
    event.update({
        "kind": "lifecycle", "stage": stage, "status": status,
        "tool": "tools/stage-hooks.sh",
        "summary": "Caller reported stage entry." if status == "started"
                   else "Caller reported stage exit.",
        "parameters": {"action": "stage_enter" if status == "started" else "stage_exit"},
        "owner_approval": {"status": "pending"},
        "evidence": [{"reference": item} for item in evidence],
        "limits": "Caller-reported only. No stage verification, acceptance, permission or transition.",
    })
    run.append(event)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    append = sub.add_parser("append", help="Read one reviewed event object from stdin")
    append.add_argument("--run-dir", required=True, type=Path)
    http = sub.add_parser("http", help="Record reviewed exchange metadata; no request execution")
    http.add_argument("--run-dir", required=True, type=Path)
    http.add_argument("--run-id", required=True)
    script = sub.add_parser("script", help="Record a fixed script lifecycle event")
    script.add_argument("tool", choices=("tools/recon.sh", "tools/connect.sh", "tools/get-token.sh"))
    script.add_argument("status", choices=sorted(STATUSES))
    stage = sub.add_parser("stage", help="Record an explicit stage entry or exit; no orchestration")
    stage.add_argument("stage", help="Stage name from 00_discover through 07_report")
    stage.add_argument("status", help="started, completed, failed or blocked")
    stage.add_argument("evidence", nargs="*", help="Up to eight reviewed local evidence references")
    args = parser.parse_args()
    try:
        if args.command in {"append", "http"}:
            raw = sys.stdin.read(MAX_INPUT + 1)
            if len(raw) > MAX_INPUT:
                raise ValueError("event input exceeds limit")
            run = RunRecord(args.run_dir)
            if args.command == "http":
                if args.run_id != run.run_id:
                    raise ValueError("HTTP hook run identity mismatch")
                run.append_http(json.loads(raw))
            else:
                run.append(json.loads(raw))
        elif args.command == "stage":
            stage_event(args.stage, args.status, args.evidence)
        else:
            script_event(args.tool, args.status)
    except (OSError, ValueError, UnicodeError) as error:
        # Do not echo the failing payload, exception values, paths or credentials.
        print(f"Run record failed ({type(error).__name__}); action must stop.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
