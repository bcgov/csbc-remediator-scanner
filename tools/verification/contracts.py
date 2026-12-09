"""Validate a verification request against a separately supplied approval.

This module validates and compares records.  It does not authenticate the
person who created an approval, read a target, perform a test, or publish proof.
The caller must obtain approvals from a trusted, access-controlled source.
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import re
from typing import Any


REQUEST_SCHEMA = "csbc.verification.request/v1"
APPROVAL_SCHEMA = "csbc.verification.approval/v1"

_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$")
_REPOSITORY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}$")
_FINDING = re.compile(r"^[A-Za-z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)*-\d+$")
_REVISION = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_METHODS = {"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE"}


class ContractError(ValueError):
    """A request or approval is malformed or outside the approved scope."""


def record_digest(value: Any) -> str:
    """Hash a JSON record in the canonical form used by approval records."""
    try:
        encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")
    except (TypeError, ValueError, UnicodeError) as exc:
        raise ContractError("record: not canonical JSON") from exc
    return hashlib.sha256(encoded).hexdigest()


def _object(value: Any, keys: set[str], field: str) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != keys:
        raise ContractError(f"{field}: unexpected or missing fields")
    return value


def _identifier(value: Any, field: str) -> str:
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise ContractError(f"{field}: invalid identifier")
    return value


def _subject(value: Any) -> dict[str, Any]:
    value = _object(value, {"repository", "issue", "finding_id", "revision"}, "subject")
    if not isinstance(value["repository"], str) or not _REPOSITORY.fullmatch(value["repository"]):
        raise ContractError("subject.repository: invalid repository")
    if type(value["issue"]) is not int or not 1 <= value["issue"] <= 2_147_483_647:
        raise ContractError("subject.issue: invalid issue number")
    if not isinstance(value["finding_id"], str) or not _FINDING.fullmatch(value["finding_id"]):
        raise ContractError("subject.finding_id: invalid finding id")
    if not isinstance(value["revision"], str) or not _REVISION.fullmatch(value["revision"]):
        raise ContractError("subject.revision: expected a full lowercase revision digest")
    return value


def _phase(value: Any) -> str:
    if value not in ("baseline", "candidate"):
        raise ContractError("phase: expected baseline or candidate")
    return value


def _implementer(value: Any, phase: str, verifier: str) -> str | None:
    if value is None and phase == "baseline":
        return None
    result = _identifier(value, "implementer_ref")
    if result == verifier:
        raise ContractError("verifier_ref: must differ from implementer_ref")
    return result


def validate_request(value: Any) -> dict[str, Any]:
    """Check an untrusted request without interpreting text as commands or URLs."""
    value = _object(value, {
        "schema", "request_id", "subject", "phase", "target_ref", "recipe_ref",
        "approval_ref", "verifier_ref", "implementer_ref",
    }, "request")
    if value["schema"] != REQUEST_SCHEMA:
        raise ContractError("request.schema: unsupported version")
    _identifier(value["request_id"], "request_id")
    _subject(value["subject"])
    phase = _phase(value["phase"])
    for key in ("target_ref", "recipe_ref", "approval_ref", "verifier_ref"):
        _identifier(value[key], key)
    _implementer(value["implementer_ref"], phase, value["verifier_ref"])
    return value


def _utc_time(value: Any, field: str) -> datetime:
    if not isinstance(value, str) or not re.fullmatch(
        r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", value
    ):
        raise ContractError(f"{field}: expected UTC timestamp")
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError as exc:
        raise ContractError(f"{field}: invalid timestamp") from exc


def _routes(value: Any) -> list[str]:
    if not isinstance(value, list) or not 1 <= len(value) <= 16:
        raise ContractError("scope.routes: expected one to sixteen exact paths")
    for route in value:
        if (
            not isinstance(route, str)
            or len(route) > 200
            or not re.fullmatch(r"/(?:[A-Za-z0-9._~-]+/)*[A-Za-z0-9._~-]*(?:\?[A-Za-z0-9._~-]+=[A-Za-z0-9._~-]*(?:&[A-Za-z0-9._~-]+=[A-Za-z0-9._~-]*)*)?", route)
            or any(part in (".", "..") for part in route.split("?", 1)[0].split("/"))
            or ("?" in route and any(re.search(r"token|secret|password|passwd|credential|authorization|api[_-]?key", item.split("=", 1)[0], re.I) for item in route.split("?", 1)[1].split("&")))
        ):
            raise ContractError("scope.routes: invalid exact path")
    if len(set(value)) != len(value):
        raise ContractError("scope.routes: duplicate path")
    return value


def validate_approval(value: Any) -> dict[str, Any]:
    """Validate a trusted approval record's contents; do not infer its origin."""
    value = _object(value, {
        "schema", "approval_id", "status", "owner_ref", "approver_ref",
        "expires_at", "scope",
    }, "approval")
    if value["schema"] != APPROVAL_SCHEMA:
        raise ContractError("approval.schema: unsupported version")
    for key in ("approval_id", "owner_ref", "approver_ref"):
        _identifier(value[key], key)
    if value["status"] != "approved":
        raise ContractError("approval.status: not approved")
    _utc_time(value["expires_at"], "expires_at")
    scope = _object(value["scope"], {
        "subject", "phase", "target_ref", "recipe_ref", "verifier_ref",
        "implementer_ref", "environment", "data_class", "identity_ref",
        "methods", "routes", "max_requests", "max_seconds", "target_sha256", "recipe_sha256",
    }, "scope")
    _subject(scope["subject"])
    phase = _phase(scope["phase"])
    for key in ("target_ref", "recipe_ref", "verifier_ref", "identity_ref"):
        _identifier(scope[key], key)
    for key in ("target_sha256", "recipe_sha256"):
        if not isinstance(scope[key], str) or not _SHA256.fullmatch(scope[key]):
            raise ContractError(f"scope.{key}: expected SHA-256 digest")
    _implementer(scope["implementer_ref"], phase, scope["verifier_ref"])
    if scope["environment"] != "lab" or scope["data_class"] != "synthetic":
        raise ContractError("scope: only synthetic lab use is supported")
    methods = scope["methods"]
    if (
        not isinstance(methods, list)
        or not methods
        or any(not isinstance(method, str) or method not in _METHODS for method in methods)
        or len(set(methods)) != len(methods)
    ):
        raise ContractError("scope.methods: invalid methods")
    _routes(scope["routes"])
    for key, maximum in (("max_requests", 100), ("max_seconds", 300)):
        if type(scope[key]) is not int or not 1 <= scope[key] <= maximum:
            raise ContractError(f"scope.{key}: invalid limit")
    return value


def authorize_request(request: Any, approval: Any, *, now: datetime | None = None) -> None:
    """Fail closed if an input request differs from the trusted approval.

    An approval record must be delivered by an authenticated, access-controlled
    coordinator; accepting one from issue text would not authorize a test.
    """
    request = validate_request(request)
    approval = validate_approval(approval)
    current = now if now is not None else datetime.now(timezone.utc)
    if current.tzinfo is None or current.utcoffset() is None:
        raise ContractError("now: timezone-aware time required")
    if current >= _utc_time(approval["expires_at"], "expires_at"):
        raise ContractError("approval: expired")
    if request["approval_ref"] != approval["approval_id"]:
        raise ContractError("approval: reference mismatch")
    scope = approval["scope"]
    for key in ("subject", "phase", "target_ref", "recipe_ref", "verifier_ref", "implementer_ref"):
        if request[key] != scope[key]:
            raise ContractError(f"approval: {key} mismatch")
