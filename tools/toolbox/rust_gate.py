"""Python side of the Rust toolbox gate (crates/toolbox-rs, binary csbc-toolbox-gate).

Nothing in the repo calls this module yet; shadow mode is off until a caller opts in.
The one subprocess here is the single approved exception: it runs the Rust binary, as a list
argv (never a shell), with the request on stdin, a hard timeout and a minimal environment.

Both gates return the same dict: {verdict, kind, reason, argv, scope}. Order of checks, which the
Rust binary must follow too: load catalog, catalog.require(tool), parse_approval, authorize,
check_parser_gate, default values plus caller values, build_argv (typed values, final argv, deny list).
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess

from .argv import build_argv, default_values
from .catalog import DEFAULT_CATALOG, load_catalog
from .dev_parser import DEV_ENV, is_dev
from .errors import ScopeError
from .gate import check_parser_gate
from .scope import _no_dup_pairs, authorize, parse_approval, utc_now

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_BINARY = ROOT / "crates" / "toolbox-rs" / "target" / "release" / "csbc-toolbox-gate"
DEFAULT_SHADOW_LOG = ROOT / "ops" / "runtime" / "gate-shadow.jsonl"
TIMEOUT_SECONDS = 10
MAX_STDOUT_BYTES = 1_000_000
STAMP = "%Y-%m-%dT%H:%M:%SZ"
DENY_KINDS = frozenset({"CatalogError", "ScopeError", "ArgvError", "GateError", "RequestError"})
_SENTINEL = "@@approval@@"


class RequestError(ValueError):
    """The call itself is malformed (bad clock text, values that are not an object)."""


def _clean(text, limit=300):
    """A short ASCII-only text, so a reason is safe to print and to compare."""
    text = str(text)
    return "".join(c if 32 <= ord(c) < 127 else "?" for c in text)[:limit]


def _deny(kind, reason):
    return {"verdict": "deny", "kind": kind, "reason": _clean(reason), "argv": None, "scope": None}


def _rust_error(reason):
    return _deny("RustGateError", reason)


# --- Python gate -----------------------------------------------------------------------------

def _load_raw(approval_raw):
    """The approval as an object. Raw text is parsed with the same duplicate-key refusal as
    read_approval; an already parsed object is used as is."""
    if isinstance(approval_raw, bytes):
        approval_raw = approval_raw.decode("utf-8", "replace")
    if not isinstance(approval_raw, str):
        return approval_raw
    try:
        return json.loads(approval_raw, object_pairs_hook=_no_dup_pairs)
    except ScopeError:
        raise
    except (ValueError, RecursionError):
        raise ScopeError("approval: not valid JSON") from None


def _clock(now):
    if now is None:
        return utc_now
    try:
        moment = datetime.strptime(now, STAMP).replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        raise RequestError("now: must be YYYY-MM-DDTHH:MM:SSZ") from None
    return lambda: moment


def _scope_dict(scope):
    return {
        "host": scope.host, "ports": list(scope.ports), "url": scope.url, "route": scope.route,
        "method": scope.method, "data_class": scope.data_class, "identity_ref": scope.identity_ref,
        "limits": dict(scope.limits), "approver": scope.approver,
        "issued_at": scope.issued_at.strftime(STAMP), "expires_at": scope.expires_at.strftime(STAMP),
        "approvals": list(scope.approvals), "placeholder": scope.placeholder,
        "network_class": scope.network_class, "egress_rule_id": scope.egress_rule_id,
        "lab_container": scope.lab_container, "oc_tunnel": scope.oc_tunnel,
    }


def python_check(tool_id, approval_raw, *, run_id=None, now=None, method=None, identity_ref=None,
                 values=None, catalog_path=DEFAULT_CATALOG, binary=None):
    """Run the existing Python gate. Never raises: any fault is a deny named by its exception class."""
    try:
        if values is not None and not isinstance(values, dict):
            raise RequestError("values: must be an object")
        clock = _clock(now)
        tool = load_catalog(catalog_path).require(tool_id)
        scope = parse_approval(_load_raw(approval_raw))
        authorize(tool, scope, run_id=run_id, now=clock, method=method, identity_ref=identity_ref)
        check_parser_gate(tool, scope)
        merged = default_values(tool, scope)
        merged.update(values or {})
        argv = build_argv(tool, scope, merged)
        return {"verdict": "allow", "kind": None, "reason": None, "argv": list(argv),
                "scope": _scope_dict(scope)}
    except Exception as error:  # fail closed: every fault, known or not, is a deny
        return _deny(type(error).__name__, error)


# --- Rust gate -------------------------------------------------------------------------------

def _request_body(tool_id, approval_raw, run_id, now, method, identity_ref, values):
    request = {"op": "check", "approval": _SENTINEL, "tool_id": tool_id, "run_id": run_id,
               "now": now, "method": method, "identity_ref": identity_ref, "values": values}
    if isinstance(approval_raw, bytes):
        approval_raw = approval_raw.decode("utf-8", "replace")
    if isinstance(approval_raw, str):
        # Raw text reaches the binary byte for byte (so a duplicate key is not hidden by Python).
        body = json.dumps(request, allow_nan=False)
        return body.replace(json.dumps(_SENTINEL), approval_raw, 1)
    request["approval"] = approval_raw
    return json.dumps(request, allow_nan=False)


def _parse_output(code, stdout):
    if code not in (0, 2, 3):
        return _rust_error(f"unknown exit code {code}")
    if len(stdout) > MAX_STDOUT_BYTES:
        return _rust_error("output too large")
    text = stdout.decode("utf-8").strip()
    if not text or "\n" in text or "\r" in text:
        return _rust_error("output is not exactly one line")
    data = json.loads(text)
    if not isinstance(data, dict):
        return _rust_error("output is not an object")
    verdict = data.get("verdict")
    if code == 3:
        return _rust_error("request or internal error: " + _clean(data.get("reason", ""), 120))
    if verdict == "allow" and code == 0:
        argv = data.get("argv")
        if (not isinstance(argv, list) or not argv or not all(isinstance(a, str) for a in argv)
                or not isinstance(data.get("scope"), dict)):
            return _rust_error("allow without a valid argv and scope")
        return {"verdict": "allow", "kind": None, "reason": None, "argv": argv,
                "scope": data["scope"]}
    if verdict == "deny" and code == 2:
        kind, reason = data.get("kind"), data.get("reason")
        if kind not in DENY_KINDS or not isinstance(reason, str):
            return _rust_error("deny without a valid kind and reason")
        return _deny(kind, reason)
    return _rust_error("verdict and exit code disagree")


def rust_check(tool_id, approval_raw, *, run_id=None, now=None, method=None, identity_ref=None,
               values=None, catalog_path=DEFAULT_CATALOG, binary=None):
    """Run the Rust gate binary. Fails closed: only exit 0 with a valid allow is an allow."""
    try:
        body = _request_body(tool_id, approval_raw, run_id, now, method, identity_ref, values)
        argv = [str(binary or DEFAULT_BINARY), "--catalog", str(catalog_path)]
        env = {"PATH": os.environ.get("PATH", ""), "HOME": os.environ.get("HOME", "")}
        if is_dev():
            env[DEV_ENV] = "1"
        done = subprocess.run(argv, input=body.encode("utf-8"), capture_output=True,
                              timeout=TIMEOUT_SECONDS, env=env, shell=False, check=False)
        return _parse_output(done.returncode, done.stdout)
    except subprocess.TimeoutExpired:
        return _rust_error("timeout")
    except OSError:
        return _rust_error("binary could not be run")
    except (ValueError, UnicodeError, RecursionError):
        return _rust_error("request or output is not valid JSON")
    except Exception:  # never raise to the caller
        return _rust_error("unexpected failure")


# --- Shadow mode -----------------------------------------------------------------------------

def _approval_sha256(approval_raw):
    try:
        if isinstance(approval_raw, bytes):
            data = approval_raw
        elif isinstance(approval_raw, str):
            data = approval_raw.encode("utf-8")
        else:
            data = json.dumps(approval_raw, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(data).hexdigest()
    except (ValueError, TypeError, UnicodeError):
        return None


def _view(result):
    return {key: result.get(key) for key in ("verdict", "kind", "reason", "argv")}


def _disagree(python, rust):
    return any(python.get(key) != rust.get(key) for key in ("verdict", "argv", "reason"))


def _append_log(entry):
    path = Path(os.environ.get("CSBC_GATE_SHADOW_LOG") or DEFAULT_SHADOW_LOG)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags, 0o600)
    with os.fdopen(descriptor, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, sort_keys=True, separators=(",", ":")) + "\n")


def shadow_check(tool_id, approval_raw, *, run_id=None, now=None, method=None, identity_ref=None,
                 values=None, catalog_path=DEFAULT_CATALOG, binary=None):
    """Run both gates and return the PYTHON result always. A disagreement is logged (never the
    approval body, only its sha256). A logging fault never changes the result."""
    kwargs = {"run_id": run_id, "now": now, "method": method, "identity_ref": identity_ref,
              "values": values, "catalog_path": catalog_path, "binary": binary}
    python = python_check(tool_id, approval_raw, **kwargs)
    rust = rust_check(tool_id, approval_raw, **kwargs)
    if _disagree(python, rust):
        try:
            _append_log({"ts": datetime.now(timezone.utc).strftime(STAMP), "tool_id": _clean(tool_id, 64),
                         "python": _view(python), "rust": _view(rust),
                         "approval_sha256": _approval_sha256(approval_raw)})
        except OSError:
            pass
    return python
