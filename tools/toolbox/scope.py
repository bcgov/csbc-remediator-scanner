"""Approval file parsing and scope checks.

An approval is a JSON file that names one tool, one exact target, the route,
the method, the data class, an identity reference (never a secret), limits,
an approver label, issue and expiry times and a run id. The executor refuses
when any field is missing, expired or different from the call.

A placeholder approval is allowed only for the synthetic lab. It is not an
attestation and not real authorization, and every output says so.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import stat

from .catalog import TIER_REFUSED
from .errors import (EGRESS_RULE, LAB_CONTAINER, NAME, OC_TUNNEL, RUN_ID, ArgvError, ScopeError,
                     looks_secret)
from .targets import (classify_host, is_bare_name, is_lab_host, parse_port,
                      parse_url, validate_host)

SCHEMA_VERSION = 1
MAX_APPROVAL_BYTES = 65_536
MAX_VALIDITY = timedelta(hours=24)
PLACEHOLDER_LABEL = ("PLACEHOLDER APPROVAL: synthetic lab only. It is not an "
                     "attestation and not real authorization.")
ALLOWED_METHODS = frozenset({"GET", "HEAD", "OPTIONS","POST", "PUT", "DELETE", "n/a"})  # tier 1 tools remain non-mutating
DATA_CLASSES = frozenset({"synthetic", "public", "internal", "confidential", "restricted"})
NETWORK_CLASSES = ("public", "private", "metadata")

_KEYS = {"schema_version", "run_id", "tool", "target", "route", "method",
         "data_class", "identity_ref", "limits", "approver", "issued_at",
         "expires_at", "approvals", "placeholder"}
_OPTIONAL = {"network_class", "egress_rule_id", "lab_container", "oc_tunnel"}
_LIMIT_KEYS = {"max_seconds", "max_rate", "max_requests_total", "max_output_bytes"}
_APPROVER = re.compile(r"^[A-Za-z0-9@_. -]{1,64}$")
_IDENTITY = re.compile(r"^(?:none|[A-Za-z0-9][A-Za-z0-9_.:-]{0,63})$")
_ROUTE = re.compile(r"^(?:n/a|/[A-Za-z0-9._~/%-]{0,200})$")
_TIME = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|[+-]\d\d:\d\d)$")


@dataclass(frozen=True)
class ApprovedScope:
    run_id: str
    tool: str
    host: str
    ports: tuple
    url: dict | None
    route: str
    method: str
    data_class: str
    identity_ref: str
    limits: dict
    approver: str
    issued_at: datetime
    expires_at: datetime
    approvals: tuple
    placeholder: bool
    network_class: str
    egress_rule_id: str | None = None
    lab_container: str | None = None  # the one lab container to attach (internal_lab mode)
    oc_tunnel: str | None = None  # oc-<app>: the app reached through the OC tunnel network

    @property
    def labels(self):
        return [PLACEHOLDER_LABEL] if self.placeholder else []


def utc_now():
    return datetime.now(timezone.utc)


def _no_dup_pairs(pairs):
    keys = [k for k, _ in pairs]
    if len(keys) != len(set(keys)):
        raise ScopeError("approval: duplicate key")
    return dict(pairs)


def _parse_time(value, field):
    if not isinstance(value, str) or not _TIME.fullmatch(value):
        raise ScopeError(f"approval.{field}: must be an ISO 8601 time with a zone")
    try:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise ScopeError(f"approval.{field}: invalid time") from None
    if moment.tzinfo is None:
        raise ScopeError(f"approval.{field}: a time zone is required")
    return moment.astimezone(timezone.utc)


def _scan_secrets(value, path="approval"):
    if isinstance(value, str):
        if looks_secret(value):
            raise ScopeError(f"{path}: looks like a credential; refused")
    elif isinstance(value, dict):
        for key, item in value.items():
            _scan_secrets(item, f"{path}.{key}")
    elif isinstance(value, list):
        for item in value:
            _scan_secrets(item, path)


def read_approval(path):
    """Read an approval file safely. Return (parsed JSON object, sha256 hex).

    The file must be a regular file (no symlink), owned by the current user,
    with a mode no wider than 0600. This stops another local user, and a file
    that another account can still change, from acting as an approval. It does
    not prove who wrote the file: a signature, or a file owned by a separate
    owner account that the agent cannot write, is the stronger control for
    phase 3 (see containers/toolbox/README.md).
    """
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(path, flags)
    except OSError:
        raise ScopeError("approval: file cannot be read") from None
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise ScopeError("approval: not a regular file")
        if hasattr(os, "getuid") and info.st_uid != os.getuid():
            raise ScopeError("approval: the file must be owned by the current user")
        if stat.S_IMODE(info.st_mode) & ~0o600:
            raise ScopeError("approval: the file mode must be 0600 or narrower")
        with os.fdopen(fd, "rb") as handle:
            fd = None
            data = handle.read(MAX_APPROVAL_BYTES + 1)
    except OSError:
        raise ScopeError("approval: file cannot be read") from None
    finally:
        if fd is not None:
            os.close(fd)
    if len(data) > MAX_APPROVAL_BYTES:
        raise ScopeError("approval: file is too large")
    try:
        raw = json.loads(data.decode("utf-8"), object_pairs_hook=_no_dup_pairs)
    except ScopeError:
        raise
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise ScopeError("approval: not valid JSON") from None
    return raw, hashlib.sha256(data).hexdigest()


def parse_approval(raw):
    """Validate the approval object. Return an ApprovedScope."""
    if not isinstance(raw, dict):
        raise ScopeError("approval: must be a JSON object")
    missing = _KEYS - set(raw)
    if missing:
        raise ScopeError(f"approval: missing field {sorted(missing)[0]}")
    if set(raw) - _KEYS - _OPTIONAL:
        raise ScopeError("approval: unknown field")
    _scan_secrets(raw)
    if type(raw["schema_version"]) is not int or raw["schema_version"] != SCHEMA_VERSION:
        raise ScopeError("approval: unknown schema version")
    run_id = raw["run_id"]
    if not isinstance(run_id, str) or not RUN_ID.fullmatch(run_id):
        raise ScopeError("approval.run_id: invalid value")
    tool = raw["tool"]
    if not isinstance(tool, str) or not NAME.fullmatch(tool):
        raise ScopeError("approval.tool: invalid value")
    if type(raw["placeholder"]) is not bool:
        raise ScopeError("approval.placeholder: must be true or false")
    approver = raw["approver"]
    if not isinstance(approver, str) or not _APPROVER.fullmatch(approver):
        raise ScopeError("approval.approver: invalid label")
    identity = raw["identity_ref"]
    if not isinstance(identity, str) or not _IDENTITY.fullmatch(identity):
        raise ScopeError("approval.identity_ref: must be a reference name or none")
    if raw["data_class"] not in DATA_CLASSES:
        raise ScopeError("approval.data_class: unknown data class")
    route = raw["route"]
    if not isinstance(route, str) or not _ROUTE.fullmatch(route) or ".." in route.split("/"):
        raise ScopeError("approval.route: invalid route")
    method = raw["method"]
    if method not in ALLOWED_METHODS:
        raise ScopeError("approval.method: a tier 1 tool allows only GET, HEAD, OPTIONS or n/a")
    network_class = raw.get("network_class", "public")
    if network_class not in NETWORK_CLASSES:
        raise ScopeError("approval.network_class: invalid value")
    egress_rule_id = raw.get("egress_rule_id")
    if egress_rule_id is not None and (not isinstance(egress_rule_id, str)
                                       or not EGRESS_RULE.fullmatch(egress_rule_id)):
        raise ScopeError("approval.egress_rule_id: invalid rule id")
    lab_container = raw.get("lab_container")
    if lab_container is not None and (not isinstance(lab_container, str)
                                      or not LAB_CONTAINER.fullmatch(lab_container)):
        raise ScopeError("approval.lab_container: invalid container name")
    oc_tunnel = raw.get("oc_tunnel")
    if oc_tunnel is not None and (not isinstance(oc_tunnel, str) or not OC_TUNNEL.fullmatch(oc_tunnel)
                                  or lab_container is not None):
        raise ScopeError("approval.oc_tunnel: invalid app name, or set together with lab_container")
    kinds = raw["approvals"]
    if not isinstance(kinds, list) or not kinds or len(kinds) > 16 \
            or not all(isinstance(k, str) and NAME.fullmatch(k) for k in kinds):
        raise ScopeError("approval.approvals: must be a list of approval kinds")

    limits = raw["limits"]
    if not isinstance(limits, dict) or set(limits) - _LIMIT_KEYS \
            or not {"max_seconds", "max_output_bytes"} <= set(limits):
        raise ScopeError("approval.limits: needs max_seconds and max_output_bytes; no unknown keys")
    for key, value in limits.items():
        if type(value) is not int or not 1 <= value <= 10 ** 9:
            raise ScopeError(f"approval.limits.{key}: must be a positive integer")

    issued = _parse_time(raw["issued_at"], "issued_at")
    expires = _parse_time(raw["expires_at"], "expires_at")
    if expires <= issued:
        raise ScopeError("approval: expires_at must be after issued_at")
    if expires - issued > MAX_VALIDITY:
        raise ScopeError("approval: validity is longer than 24 hours")

    target = raw["target"]
    if not isinstance(target, dict) or set(target) not in ({"host", "ports"}, {"url"}):
        raise ScopeError("approval.target: needs exactly host and ports, or url")
    try:
        if "url" in target:
            url = parse_url(target["url"])
            host, ports = url["host"], (url["port"],)
        else:
            url = None
            _, host = validate_host(target["host"])
            ports = target["ports"]
            if not isinstance(ports, list) or not ports or len(ports) > 100:
                raise ScopeError("approval.target.ports: must be a short list")
            if any(type(p) is not int for p in ports):
                raise ScopeError("approval.target.ports: must be integers")
            ports = tuple(sorted({parse_port(p) for p in ports}))
    except ArgvError as error:
        raise ScopeError(f"approval.target: {error}") from None

    return ApprovedScope(
        run_id=run_id, tool=tool, host=host, ports=tuple(ports), url=url,
        route=route, method=method, data_class=raw["data_class"],
        identity_ref=identity, limits=dict(limits), approver=approver,
        issued_at=issued, expires_at=expires, approvals=tuple(kinds),
        placeholder=raw["placeholder"], network_class=network_class,
        egress_rule_id=egress_rule_id,
        lab_container=lab_container, oc_tunnel=oc_tunnel)


def authorize(tool, scope, *, run_id=None, now=None, method=None, identity_ref=None):
    """Check an ApprovedScope against the catalog tool and the call.

    `now` is a callable returning an aware datetime (injectable clock).
    `run_id`, `method` and `identity_ref` are optional facts of the call. When
    a caller gives one, it must equal the approval.
    Raises ScopeError on any fault. Returns the scope when all checks pass.
    """
    moment = (now or utc_now)()
    if moment.tzinfo is None:
        raise ScopeError("clock: an aware time is required")
    if tool.tier != 1:
        raise ScopeError(TIER_REFUSED)
    if scope.tool != tool.id:
        raise ScopeError("approval: it names a different tool")
    if run_id is not None and scope.run_id != run_id:
        raise ScopeError("approval: it names a different run id")
    if moment < scope.issued_at:
        raise ScopeError("approval: not yet valid")
    if moment >= scope.expires_at:
        raise ScopeError("approval: expired")
    for kind in tool.required_approvals:
        if kind not in scope.approvals:
            raise ScopeError(f"approval: required approval kind missing: {kind}")
    if method is not None and method != scope.method:
        raise ScopeError("approval: the call method differs from the approved method")
    if identity_ref is not None and identity_ref != scope.identity_ref:
        raise ScopeError("approval: the call identity differs from the approved identity")
    actual = classify_host(scope.host)
    if scope.network_class != actual:
        raise ScopeError(
            f"approval: the target is {actual}; the approval must list network_class {actual}")
    if scope.placeholder and actual == "metadata":
        raise ScopeError("approval: a placeholder approval cannot name a metadata target")
    if is_bare_name(scope.host) and scope.host != "localhost":
        raise ScopeError("approval: a bare single-label host name is not allowed; use a full name or an address")
    if scope.placeholder:
        if not is_lab_host(scope.host):
            raise ScopeError("approval: a placeholder approval is allowed only for the synthetic lab")
        if scope.data_class != "synthetic":
            raise ScopeError("approval: a placeholder approval needs data class synthetic")
    tool_seconds = tool.limits["max_seconds"]
    if scope.limits["max_seconds"] > tool_seconds:
        raise ScopeError("approval: max_seconds is above the tool limit")
    if scope.limits["max_output_bytes"] > tool.limits["max_output_bytes"]:
        raise ScopeError("approval: max_output_bytes is above the tool limit")
    rate = tool.limits.get("max_packets_per_second") or tool.limits.get("max_requests_per_second")
    if "max_rate" in scope.limits and rate and scope.limits["max_rate"] > rate:
        raise ScopeError("approval: max_rate is above the tool limit")
    total = tool.limits.get("max_requests_total")
    if "max_requests_total" in scope.limits and total and scope.limits["max_requests_total"] > total:
        raise ScopeError("approval: max_requests_total is above the tool limit")
    return scope


def route_allows(scope, path):
    """True when a URL path is inside the approved route."""
    route = scope.route
    if route == "n/a":
        return False
    base = route.rstrip("/")
    return base == "" or path == base or path.startswith(base + "/") or path == route
