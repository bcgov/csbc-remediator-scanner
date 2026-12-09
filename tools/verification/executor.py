"""Execute a constrained, explicitly scoped synthetic HTTP verification.

The request, approval, target registry and recipe must arrive through their
documented trust boundaries.  This executor is a development capability, not
an authentication system, scanner certification, or proof publisher.
"""

from __future__ import annotations

from datetime import datetime, timezone
from contextlib import contextmanager
import http.client
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import threading
import time
from typing import Any
from urllib.parse import urlsplit
import uuid

from .contracts import ContractError, _identifier, _object, _routes, authorize_request, record_digest


TARGET_SCHEMA = "csbc.verification.target/v1"
RECIPE_SCHEMA = "csbc.verification.recipe/v1"
RESULT_SCHEMA = "csbc.verification.result/v1"
_ROOT = Path(__file__).resolve().parents[2]
_BODY_LIMIT = 65_536
_MAX_MARKER = 128
_HEADER_NAMES = frozenset({
    "server", "x-powered-by", "x-aspnet-version", "strict-transport-security",
    "x-content-type-options", "x-frame-options", "content-security-policy",
})


def _timestamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _target(value: Any, request: dict[str, Any]) -> tuple[str, str, int]:
    value = _object(value, {
        "schema", "target_ref", "environment", "data_class", "revision", "origin",
    }, "target")
    if value["schema"] != TARGET_SCHEMA:
        raise ContractError("target.schema: unsupported version")
    _identifier(value["target_ref"], "target_ref")
    if value["target_ref"] != request["target_ref"]:
        raise ContractError("target: reference mismatch")
    if value["environment"] != "lab" or value["data_class"] != "synthetic":
        raise ContractError("target: only synthetic lab use is supported")
    if value["revision"] != request["subject"]["revision"]:
        raise ContractError("target: revision mismatch")
    origin = value["origin"]
    if not isinstance(origin, str) or len(origin) > 300:
        raise ContractError("target.origin: invalid origin")
    try:
        parsed = urlsplit(origin)
        port = parsed.port
    except ValueError as exc:
        raise ContractError("target.origin: invalid origin") from exc
    if (
        parsed.scheme not in ("http", "https")
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
        or any(ord(char) < 33 or ord(char) > 126 for char in origin)
    ):
        raise ContractError("target.origin: expected an HTTP(S) origin")
    if port is not None and not 1 <= port <= 65535:
        raise ContractError("target.origin: invalid port")
    return parsed.scheme, parsed.hostname, port or (443 if parsed.scheme == "https" else 80)


def _expectation(value: Any, field: str) -> dict[str, Any]:
    allowed = ({"status", "body_contains"}, {"status", "body_equals"}, {"status", "header"},
               {"status", "body_contains", "header"}, {"status", "body_equals", "header"})
    if not isinstance(value, dict) or set(value) not in allowed:
        raise ContractError(f"{field}: unexpected or missing fields")
    if type(value["status"]) is not int or not 100 <= value["status"] <= 599:
        raise ContractError(f"{field}.status: invalid status")
    if "body_contains" in value or "body_equals" in value:
        marker = value.get("body_contains", value.get("body_equals"))
        if not _text(marker):
            raise ContractError(f"{field}.body_contains: invalid marker")
    if "header" in value:
        _header(value["header"], f"{field}.header")
    return value


def _text(value: Any) -> bool:
    return (isinstance(value, str) and bool(value) and len(value) <= _MAX_MARKER
            and re.fullmatch(r"[ -~]+", value) is not None)


def _header(value: Any, field: str) -> None:
    if not isinstance(value, dict) or not {"name", "op"} <= set(value) <= {"name", "op", "value"}:
        raise ContractError(f"{field}: unexpected or missing fields")
    if value["name"] not in _HEADER_NAMES:
        raise ContractError(f"{field}.name: header not allowed")
    if value["op"] not in ("equals", "contains", "absent"):
        raise ContractError(f"{field}.op: invalid operation")
    if (value["op"] == "absent") == ("value" in value) or ("value" in value and not _text(value["value"])):
        raise ContractError(f"{field}.value: invalid value")


def _step(value: Any, field: str, expectation_keys: set[str]) -> dict[str, Any]:
    value = _object(value, {"method", "path"} | expectation_keys, field)
    # This initial executor deliberately supports read-only requests only.
    if value["method"] != "GET":
        raise ContractError(f"{field}.method: only GET is supported")
    _routes([value["path"]])
    for key in expectation_keys:
        _expectation(value[key], f"{field}.{key}")
    return value


def _recipe(value: Any, request: dict[str, Any], approval: dict[str, Any]) -> dict[str, Any]:
    value = _object(value, {"schema", "recipe_ref", "identity_ref", "control", "probe"}, "recipe")
    if value["schema"] != RECIPE_SCHEMA:
        raise ContractError("recipe.schema: unsupported version")
    _identifier(value["recipe_ref"], "recipe_ref")
    if value["recipe_ref"] != request["recipe_ref"]:
        raise ContractError("recipe: reference mismatch")
    if value["identity_ref"] != approval["scope"]["identity_ref"]:
        raise ContractError("recipe: identity mismatch")
    # Authentication is not implemented in this synthetic lab capability.
    if value["identity_ref"] != "lab-anonymous":
        raise ContractError("recipe: unsupported identity")
    control = _step(value["control"], "control", {"expected"})
    probe = _step(value["probe"], "probe", {"vulnerable", "not_vulnerable"})
    scope = approval["scope"]
    if scope["max_requests"] < 2:
        raise ContractError("scope: insufficient request limit for control and probe")
    for step in (control, probe):
        if step["method"] not in scope["methods"] or step["path"] not in scope["routes"]:
            raise ContractError("recipe: request outside approved scope")
    return value


def _preflight() -> None:
    """Run the existing host reconnaissance and stop on known privilege risks."""
    if not hasattr(os, "geteuid") or os.geteuid() == 0 or 0 in os.getgroups():
        raise ContractError("host: root or unknown privileges")
    try:
        completed = subprocess.run(
            ["bash", str(_ROOT / "tools" / "recon.sh")],
            cwd=_ROOT,
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=10,
            text=True,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ContractError("host: reconnaissance unavailable") from exc
    if completed.returncode != 0 or "WARNING:" in completed.stdout:
        raise ContractError("host: reconnaissance found an elevated or unknown environment")
    hostname = socket.gethostname().lower()
    if re.search(r"(?:^|[-_.])prod(?:uction)?(?:$|[-_.0-9])", hostname):
        raise ContractError("host: production-like hostname")


def _request_once(origin: tuple[str, str, int], method: str, path: str, timeout: float) -> tuple[int, bytes, list[tuple[str, str]]]:
    scheme, host, port = origin
    connection_type = http.client.HTTPSConnection if scheme == "https" else http.client.HTTPConnection
    connection = connection_type(host, port, timeout=timeout)
    try:
        # http.client does not follow redirects or consult HTTP proxy variables.
        connection.request(method, path, headers={"Accept": "application/json", "Connection": "close"})
        response = connection.getresponse()
        body = response.read(_BODY_LIMIT + 1)
        if len(body) > _BODY_LIMIT:
            raise ContractError("response: body exceeds limit")
        if response.length is not None and response.length != 0:
            raise ContractError("response: truncated body")
        return response.status, body, response.getheaders()
    finally:
        connection.close()


def _header_matches(headers: list[tuple[str, str]], check: dict[str, Any]) -> bool:
    # Names match case-insensitively; a repeated header's values are joined with ", " before the
    # case-sensitive compare, after trimming each value.
    values = [value.strip() for name, value in headers if name.lower() == check["name"]]
    if check["op"] == "absent":
        return not values
    if not values:
        return False
    joined = ", ".join(values)
    return joined == check["value"] if check["op"] == "equals" else check["value"] in joined


def _matches(status: int, body: bytes, headers: list[tuple[str, str]], expectation: dict[str, Any]) -> bool:
    if status != expectation["status"]:
        return False
    if "body_equals" in expectation and body != expectation["body_equals"].encode("utf-8"):
        return False
    if "body_contains" in expectation and expectation["body_contains"].encode("utf-8") not in body:
        return False
    return "header" not in expectation or _header_matches(headers, expectation["header"])


@contextmanager
def _bounded_alarm(seconds: int):
    """Enforce a wall-clock limit in the dedicated POSIX worker process."""
    if (
        not hasattr(signal, "setitimer")
        or threading.current_thread() is not threading.main_thread()
        or signal.getitimer(signal.ITIMER_REAL) != (0.0, 0.0)
    ):
        raise ContractError("host: dedicated POSIX worker required for time limit")
    previous = signal.getsignal(signal.SIGALRM)

    def expire(_signum, _frame):
        raise TimeoutError("time limit")

    signal.signal(signal.SIGALRM, expire)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def execute(request: dict[str, Any], approval: dict[str, Any], target: dict[str, Any], recipe: dict[str, Any]) -> dict[str, Any]:
    """Run an approved, synthetic two-request recipe and return sanitized facts.

    Approval/source authentication, target revision attestation, network
    isolation and human evidence review belong to the trusted coordinator.
    A returned `not_reproduced` is not an automatic `closed` verdict.
    """
    if isinstance(recipe, dict) and recipe.get("schema") == "csbc.verification.browser-recipe/v1":
        from .browser import execute_browser
        return execute_browser(request, approval, target, recipe)
    authorize_request(request, approval)
    if record_digest(target) != approval["scope"]["target_sha256"]:
        raise ContractError("target: content differs from approved record")
    if record_digest(recipe) != approval["scope"]["recipe_sha256"]:
        raise ContractError("recipe: content differs from approved record")
    origin = _target(target, request)
    recipe = _recipe(recipe, request, approval)
    _preflight()
    scope = approval["scope"]
    started_at = _timestamp()
    deadline = time.monotonic() + scope["max_seconds"]
    checks: list[dict[str, Any]] = []
    result = {
        "schema": RESULT_SCHEMA,
        "run_id": str(uuid.uuid4()),
        "request_id": request["request_id"],
        "subject": dict(request["subject"]),
        "phase": request["phase"],
        "target_ref": request["target_ref"],
        "recipe_ref": request["recipe_ref"],
        "approval_ref": request["approval_ref"],
        "verifier_ref": request["verifier_ref"],
        "implementer_ref": request["implementer_ref"],
        "executor": {"name": "synthetic-http", "version": "0.1.0", "provider": "none"},
        "target_sha256": scope["target_sha256"],
        "recipe_sha256": scope["recipe_sha256"],
        "started_at": started_at,
        "finished_at": None,
        "status": "inconclusive",
        "checks": checks,
        "limitations": [
            "Synthetic lab only; source authentication and target revision require independent verification.",
            "No raw traffic is recorded; human review is required before publishing evidence.",
        ],
    }
    try:
        with _bounded_alarm(scope["max_seconds"]):
            for kind in ("control", "probe"):
                # Approval expiry and request scope are checked again before each request.
                authorize_request(request, approval)
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError("time limit")
                step = recipe[kind]
                status, body, headers = _request_once(origin, step["method"], step["path"], remaining)
                if kind == "control":
                    passed = _matches(status, body, headers, step["expected"])
                    checks.append({"kind": kind, "http_status": status, "outcome": "passed" if passed else "failed"})
                    if not passed:
                        break
                else:
                    vulnerable = _matches(status, body, headers, step["vulnerable"])
                    not_vulnerable = _matches(status, body, headers, step["not_vulnerable"])
                    outcome = "ambiguous" if vulnerable == not_vulnerable else "observed" if vulnerable else "not_observed"
                    checks.append({"kind": kind, "http_status": status, "outcome": outcome})
                    if outcome == "observed":
                        result["status"] = "confirmed"
                    elif outcome == "not_observed":
                        result["status"] = "not_reproduced"
    except (ContractError, OSError, TimeoutError, http.client.HTTPException):
        # Never copy exception details, raw traffic, target URLs or credentials to results.
        checks.append({"kind": "execution", "outcome": "incomplete"})
    result["finished_at"] = _timestamp()
    return result
