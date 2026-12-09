"""Load and validate config/tools.json. Fail closed on any fault.

One fault makes the whole catalog unusable: the loader raises CatalogError
and returns nothing. A loaded catalog still refuses a tool that is unknown,
disabled, not loadable or not tier 1 when a caller asks for it with `require`.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import stat

from .catalog_door import check_catalog_door
from .denylist import matches_deny
from .errors import DIGEST, EGRESS_RULE, NAME, CatalogError, ToolboxError

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CATALOG = ROOT / "config" / "tools.json"

SCHEMA_VERSION = 1
MAX_CATALOG_BYTES = 1_048_576
MAX_OUTPUT_LIMIT = 16 * 1_048_576
TIER_REFUSED = "tier 2 and tier 3 tools are not supported in this version"

# The only placeholder names. Each has a typed validator in argv.py. A
# template that uses any other name is a free-form placeholder and is refused.
PLACEHOLDER_TYPES = frozenset({
    "target_host", "target_url", "port_list", "max_rate",
    "host_timeout_s", "max_minutes", "spider_minutes", "openapi_url", "http_methods",
})
# DEV: the one dash token that may hold a placeholder (ZAP -z value, split by shlex in the image).
OPENAPI_TOKEN = "-Xmx2g -config selenium.firefoxBinary=/bin/false -openapiurl {openapi_url}"  # heap + DOM XSS cannot launch Firefox (csbc-cnh.7.10)

_TOP_KEYS = {"schema_version", "rules", "tools", "http_methods", "scan_modes", "gated_capabilities"}
_OPTIONAL_TOP_KEYS = {"http_methods", "scan_modes", "gated_capabilities"}
HTTP_METHODS = ("GET", "HEAD", "OPTIONS", "POST", "PUT", "DELETE", "PATCH")
ZAP_PROFILES = ("baseline", "active")
_MODE_KEYS = {"tool", "profile", "ports", "max_seconds", "max_rate", "max_requests_total",
              "spider_minutes", "max_output_bytes"}
_MODE_BOUNDS = (("max_seconds", "max_seconds"), ("max_requests_total", "max_requests_total"),
                ("max_output_bytes", "max_output_bytes"))
_RULE_KEYS = {"model_gets_shell", "free_form_args"}
_TOOL_KEYS = {"id", "tier", "enabled_default", "loadable", "image", "argv_template",
              "flag_deny_list", "required_approvals", "limits", "network_policy",
              "parser", "tmpfs", "parser_status", "container_user", "output", "workdir"}
_OPTIONAL_TOOL_KEYS = {"tmpfs", "parser_status", "container_user", "output", "workdir"}
_IMAGE_KEYS = {"upstream", "image_digest"}
_PARSER_KEYS = {"id", "status"}
_LIMIT_INT_KEYS = ("max_seconds", "max_packets_per_second",
                   "max_requests_per_second", "max_requests_total",
                   "max_output_bytes", "max_hosts", "max_ports")
_PLACEHOLDER = re.compile(r"\{([^{}]*)\}")
_BINARY = re.compile(r"^/?[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")
EGRESS_MODES = ("internal", "internal_lab")
# How far a parser was checked: "fixture_validated" means golden fixtures only;
# "live_validated" means the owner compared it with a real run of the tool.
PARSER_VALIDATION = ("unimplemented", "fixture_validated", "live_validated")
MAX_TMPFS_MB = 512
_TMPFS_PATH = re.compile(r"^/[A-Za-z0-9_][A-Za-z0-9_./-]{0,127}$")
# A numeric uid:gid of at least four digits each: root (0), system ids, names and a
# bare uid are never allowed.
DEFAULT_CONTAINER_USER = "10001:10001"
_CONTAINER_USER = re.compile(r"^[1-9][0-9]{3,6}:[1-9][0-9]{3,6}$")
_OUT_FILE_NAME = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}$")


@dataclass(frozen=True)
class Tool:
    id: str
    tier: int
    enabled_default: bool
    loadable: bool
    image_upstream: str | None
    image_digest: str | None
    template: tuple
    deny_list: tuple
    required_approvals: tuple
    limits: dict
    parser_id: str | None
    parser_status: str
    egress_rule_id: str | None = None  # the owner egress rule that must be verified
    egress_mode: str = "internal"  # internal (iptables rule) or internal_lab (synthetic lab)
    oc_tunnel: bool = False  # passive tool allowed through the OC tunnel network
    parser_validation: str = "unimplemented"  # see PARSER_VALIDATION
    tmpfs: tuple = ()  # ((absolute path, size in MB), ...); empty means only /tmp, 16 MB
    container_user: str = DEFAULT_CONTAINER_USER  # numeric uid:gid, never root
    output: tuple | None = None  # (absolute mount target in the container, output file name)
    workdir: str | None = None  # absolute working directory in the container (a writable tmpfs)

    def placeholders(self):
        return placeholders_of(self.template)

    def literals(self):
        return tuple(t for t in self.template if not _PLACEHOLDER.search(t))


@dataclass(frozen=True)
class Catalog:
    tools: dict

    def get(self, tool_id):
        tool = self.tools.get(tool_id) if isinstance(tool_id, str) else None
        if tool is None:
            raise CatalogError("unknown tool id")
        return tool

    def require(self, tool_id):
        """Return a tool that may run, or refuse."""
        tool = self.get(tool_id)
        if tool.tier != 1:
            raise CatalogError(TIER_REFUSED)
        if not tool.loadable:
            raise CatalogError("the tool is not loadable")
        if not tool.enabled_default:
            raise CatalogError("the tool is disabled")
        return tool


def placeholders_of(template):
    names = []
    for token in template:
        names.extend(_PLACEHOLDER.findall(token))
    return names


def _object(value, field, keys, required=None):
    if not isinstance(value, dict):
        raise CatalogError(f"{field}: must be an object")
    extra = set(value) - keys
    missing = (keys if required is None else required) - set(value)
    if extra:
        raise CatalogError(f"{field}: unknown field")
    if missing:
        raise CatalogError(f"{field}: missing field {sorted(missing)[0]}")
    return value


def _int(value, field, minimum=0, maximum=10 ** 9):
    if type(value) is not int or not minimum <= value <= maximum:
        raise CatalogError(f"{field}: must be an integer from {minimum} to {maximum}")
    return value


def _no_dup_pairs(pairs):
    keys = [k for k, _ in pairs]
    if len(keys) != len(set(keys)):
        raise CatalogError("duplicate key in the catalog file")
    return dict(pairs)


def _read(path):
    path = Path(path)
    try:
        info = os.lstat(path)
        if not stat.S_ISREG(info.st_mode):
            raise CatalogError("the catalog is not a regular file")
        with open(path, "rb") as handle:
            data = handle.read(MAX_CATALOG_BYTES + 1)
    except OSError:
        raise CatalogError("the catalog cannot be read") from None
    if len(data) > MAX_CATALOG_BYTES:
        raise CatalogError("the catalog is too large")
    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=_no_dup_pairs)
    except CatalogError:
        raise
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise CatalogError("the catalog is not valid JSON") from None


def _parse_template(tool_id, template, deny_list):
    field = f"{tool_id}.argv_template"
    if not isinstance(template, list) or not template or len(template) > 64:
        raise CatalogError(f"{field}: must be a non-empty list of strings")
    for token in template:
        if not isinstance(token, str) or not token or len(token) > 300:
            raise CatalogError(f"{field}: each token must be a short non-empty string")
        if any(ord(c) < 32 or ord(c) == 127 for c in token):
            raise CatalogError(f"{field}: control characters are not allowed")
    if _PLACEHOLDER.search(template[0]) or not _BINARY.fullmatch(template[0]):
        raise CatalogError(f"{field}: the first token must be a fixed program name")
    seen = []
    for token in template:
        names = _PLACEHOLDER.findall(token)
        if _PLACEHOLDER.sub("", token).count("{") or _PLACEHOLDER.sub("", token).count("}"):
            raise CatalogError(f"{field}: malformed placeholder")
        for name in names:
            if name not in PLACEHOLDER_TYPES:
                raise CatalogError(f"{field}: free-form or unknown placeholder")
            if name in seen:
                raise CatalogError(f"{field}: a placeholder is used twice")
            seen.append(name)
        if names and token.startswith("-") and token != OPENAPI_TOKEN:
            raise CatalogError(f"{field}: a flag cannot carry a placeholder")
        if not names:
            entry = matches_deny(token, deny_list, template_literal=True)
            if entry is not None:
                raise CatalogError(f"{field}: the template holds a deny-list flag")
    return tuple(template)


def _parse_tmpfs(field, raw):
    """Return ((path, size_mb), ...). Every entry is mounted noexec and nosuid."""
    if not isinstance(raw, list) or len(raw) > 4:
        raise CatalogError(f"{field}.tmpfs: must be a short list")
    found = []
    for item in raw:
        _object(item, f"{field}.tmpfs", {"path", "size_mb"})
        path = item["path"]
        if not isinstance(path, str) or not _TMPFS_PATH.fullmatch(path) \
                or ".." in path.split("/") or "//" in path or path.endswith("/"):
            raise CatalogError(f"{field}.tmpfs.path: must be a plain absolute path")
        size = _int(item["size_mb"], f"{field}.tmpfs.size_mb", 1, MAX_TMPFS_MB)
        if any(path == known for known, _ in found):
            raise CatalogError(f"{field}.tmpfs: a path is listed twice")
        found.append((path, size))
    return tuple(found)


def _parse_container_user(field, raw):
    if not isinstance(raw, str) or not _CONTAINER_USER.fullmatch(raw):
        raise CatalogError(f"{field}.container_user: must be a numeric uid:gid, never root")
    return raw


def _parse_output(field, raw, template, tmpfs):
    """Return (mount, file). The template must name the file once, as a relative token."""
    _object(raw, f"{field}.output", {"mount", "file"})
    mount, name = raw["mount"], raw["file"]
    if not isinstance(mount, str) or not _TMPFS_PATH.fullmatch(mount) \
            or ".." in mount.split("/") or "//" in mount or mount.endswith("/"):
        raise CatalogError(f"{field}.output.mount: must be a plain absolute path")
    if not isinstance(name, str) or not _OUT_FILE_NAME.fullmatch(name) or name in (".", ".."):
        raise CatalogError(f"{field}.output.file: must be a plain file name")
    if any(mount == path for path, _ in tmpfs):
        raise CatalogError(f"{field}.output.mount: must not be a tmpfs path")
    if sum(1 for token in template if token == name) != 1:
        raise CatalogError(f"{field}.output: the template must hold the file name exactly once")
    if any(mount in token for token in template):
        raise CatalogError(f"{field}.output: the template must not hold the mount path")
    return (mount, name)


def _validate_tool(raw, index):
    field = f"tools[{index}]"
    _object(raw, field, _TOOL_KEYS, _TOOL_KEYS - _OPTIONAL_TOOL_KEYS)
    tool_id = raw["id"]
    if not isinstance(tool_id, str) or not NAME.fullmatch(tool_id):
        raise CatalogError(f"{field}.id: invalid id")
    field = tool_id
    tier = raw["tier"]
    if type(tier) is not int or tier != 1:
        raise CatalogError(f"{field}: {TIER_REFUSED}")
    for key in ("enabled_default", "loadable"):
        if type(raw[key]) is not bool:
            raise CatalogError(f"{field}.{key}: must be true or false")

    image = _object(raw["image"], f"{field}.image", _IMAGE_KEYS)
    upstream, digest = image["upstream"], image["image_digest"]
    if digest is not None and (not isinstance(digest, str) or not DIGEST.fullmatch(digest)):
        raise CatalogError(f"{field}.image.image_digest: must be null or sha256:<64 hex>")
    if raw["loadable"] and (not isinstance(upstream, str) or not upstream.strip()
                            or len(upstream) > 200):
        raise CatalogError(f"{field}.image.upstream: a loadable tool needs an image name")
    if upstream is not None and not isinstance(upstream, str):
        raise CatalogError(f"{field}.image.upstream: must be a string or null")

    deny = raw["flag_deny_list"]
    if not isinstance(deny, list) or not all(isinstance(d, str) and d for d in deny) \
            or len(deny) > 200:
        raise CatalogError(f"{field}.flag_deny_list: must be a list of strings")
    if not deny:
        raise CatalogError(f"{field}.flag_deny_list: must not be empty")

    template = _parse_template(tool_id, raw["argv_template"], deny)

    approvals = raw["required_approvals"]
    if not isinstance(approvals, list) or not all(
            isinstance(a, str) and NAME.fullmatch(a) for a in approvals):
        raise CatalogError(f"{field}.required_approvals: must be a list of names")
    if "recon_connectivity_approval" not in approvals:
        raise CatalogError(f"{field}.required_approvals: the recon approval is required")

    limits = raw["limits"]
    if not isinstance(limits, dict):
        raise CatalogError(f"{field}.limits: must be an object")
    for key in _LIMIT_INT_KEYS:
        if key in limits and limits[key] is not None:
            _int(limits[key], f"{field}.limits.{key}")
    for key in ("max_seconds", "max_output_bytes", "max_hosts"):
        if limits.get(key) is None or limits[key] < 1:
            raise CatalogError(f"{field}.limits.{key}: a limit is missing")
    if limits["max_hosts"] != 1:
        raise CatalogError(f"{field}.limits.max_hosts: must be 1 (single host)")
    if limits["max_output_bytes"] > MAX_OUTPUT_LIMIT:
        raise CatalogError(f"{field}.limits.max_output_bytes: above the global cap")
    names = placeholders_of(template)
    if "max_rate" in names and not (limits.get("max_packets_per_second")
                                    or limits.get("max_requests_per_second")):
        raise CatalogError(f"{field}.limits: a rate limit is missing")
    if "port_list" in names and not limits.get("max_ports"):
        raise CatalogError(f"{field}.limits.max_ports: a limit is missing")
    policy = raw["network_policy"]
    if not isinstance(policy, dict):
        raise CatalogError(f"{field}.network_policy: must be an object")
    if policy.get("other_egress") != "deny":
        raise CatalogError(f"{field}.network_policy: other egress must be deny")

    egress_rule_id = policy.get("egress_rule_id")
    if egress_rule_id is not None and (
            not isinstance(egress_rule_id, str) or not EGRESS_RULE.fullmatch(egress_rule_id)):
        raise CatalogError(f"{field}.network_policy.egress_rule_id: must be null or a rule id")
    egress_mode = policy.get("egress_mode", "internal")
    if egress_mode not in EGRESS_MODES:
        raise CatalogError(f"{field}.network_policy.egress_mode: must be internal or internal_lab")

    oc_tunnel = policy.get("oc_tunnel", False)
    if not isinstance(oc_tunnel, bool):
        raise CatalogError(f"{field}.network_policy.oc_tunnel: must be true or false")

    parser = _object(raw["parser"], f"{field}.parser", _PARSER_KEYS)
    if parser["status"] not in ("implemented", "unimplemented"):
        raise CatalogError(f"{field}.parser.status: invalid value")
    if parser["id"] is not None and not isinstance(parser["id"], str):
        raise CatalogError(f"{field}.parser.id: must be a string or null")

    validation = raw.get("parser_status", "unimplemented")
    if validation not in PARSER_VALIDATION:
        raise CatalogError(f"{field}.parser_status: invalid value")
    if validation != "unimplemented" and parser["status"] != "implemented":
        raise CatalogError(f"{field}.parser_status: a parser that is not implemented cannot be validated")
    tmpfs = _parse_tmpfs(field, raw.get("tmpfs", []))

    container_user = _parse_container_user(field, raw.get("container_user", DEFAULT_CONTAINER_USER))
    workdir = raw.get("workdir")
    if workdir is not None and (not isinstance(workdir, str) or not _TMPFS_PATH.fullmatch(workdir)
                                or ".." in workdir.split("/") or "//" in workdir
                                or workdir.endswith("/")):
        raise CatalogError(f"{field}.workdir: must be a plain absolute path")
    output = None
    if "output" in raw:
        output = _parse_output(field, raw["output"], template, tmpfs)
    elif any(t.startswith(("/out", "/zap/wrk")) or t.endswith((".json", ".jsonl"))
             for t in template):
        raise CatalogError(f"{field}.argv_template: an output file token needs an output entry")

    return Tool(
        id=tool_id, tier=tier, enabled_default=raw["enabled_default"],
        loadable=raw["loadable"], image_upstream=upstream, image_digest=digest,
        template=template, deny_list=tuple(deny), required_approvals=tuple(approvals),
        limits=dict(limits), parser_id=parser["id"], parser_status=parser["status"],
        egress_rule_id=egress_rule_id, egress_mode=egress_mode, oc_tunnel=oc_tunnel,
        parser_validation=validation, tmpfs=tmpfs,
        container_user=container_user, output=output, workdir=workdir)


def parse_http_methods(raw):
    """The method ceiling for every app. Fails closed on an unknown or repeated method."""
    if not isinstance(raw, list) or not raw or len(set(raw)) != len(raw) \
            or any(m not in HTTP_METHODS for m in raw):
        raise CatalogError("http_methods: must be a list of known HTTP methods")
    return tuple(raw)


def parse_scan_modes(raw, tools_raw):
    """Named scan modes, each bounded by the limits of the tool it names."""
    if not isinstance(raw, dict) or len(raw) > 64:
        raise CatalogError("scan_modes: must be an object")
    limits = {t.get("id"): t.get("limits") or {} for t in tools_raw if isinstance(t, dict)}
    for name, mode in raw.items():
        field = f"scan_modes.{name}"
        if not isinstance(name, str) or not NAME.fullmatch(name):
            raise CatalogError("scan_modes: invalid mode name")
        _object(mode, field, _MODE_KEYS, {"tool", "max_seconds"})
        if mode["tool"] not in limits:
            raise CatalogError(f"{field}.tool: unknown tool")
        cap = limits[mode["tool"]]
        for key, bound in _MODE_BOUNDS:
            if key in mode and (cap.get(bound) is None
                                or _int(mode[key], f"{field}.{key}", 1) > cap[bound]):
                raise CatalogError(f"{field}.{key}: above the tool limit")
        if "max_rate" in mode:
            rate = cap.get("max_packets_per_second") or cap.get("max_requests_per_second")
            if not rate or _int(mode["max_rate"], f"{field}.max_rate", 1) > rate:
                raise CatalogError(f"{field}.max_rate: above the tool limit")
        if "spider_minutes" in mode:
            _int(mode["spider_minutes"], f"{field}.spider_minutes", 1, 10)
        if mode.get("profile", "baseline") not in ZAP_PROFILES:
            raise CatalogError(f"{field}.profile: unknown profile")
        ports = mode.get("ports")
        if ports is not None:
            if not isinstance(ports, list) or not ports or len(set(ports)) != len(ports) \
                    or len(ports) > (cap.get("max_ports") or 0):
                raise CatalogError(f"{field}.ports: must be a short list without repeats")
            for port in ports:
                _int(port, f"{field}.ports", 1, 65535)
    return raw


def load_catalog(path=DEFAULT_CATALOG):
    """Return a Catalog, or raise CatalogError. Nothing is partly loaded."""
    if Path(path) == DEFAULT_CATALOG:
        check_catalog_door()  # observe mode only logs; enforce mode raises CatalogError
    raw = _read(path)
    _object(raw, "catalog", _TOP_KEYS, _TOP_KEYS - _OPTIONAL_TOP_KEYS)
    if type(raw["schema_version"]) is not int or raw["schema_version"] != SCHEMA_VERSION:
        raise CatalogError("catalog: unknown schema version")
    rules = _object(raw["rules"], "rules", _RULE_KEYS)
    if rules["model_gets_shell"] is not False or rules["free_form_args"] is not False:
        raise CatalogError("rules: the model must not get a shell or free-form arguments")
    tools_raw = raw["tools"]
    if not isinstance(tools_raw, list) or not tools_raw or len(tools_raw) > 64:
        raise CatalogError("catalog.tools: must be a non-empty list")
    tools = {}
    for index, item in enumerate(tools_raw):
        tool = _validate_tool(item, index)
        if tool.id in tools:
            raise CatalogError(f"{tool.id}: duplicate tool id")
        tools[tool.id] = tool
    if "http_methods" in raw:
        parse_http_methods(raw["http_methods"])
    if "scan_modes" in raw:
        parse_scan_modes(raw["scan_modes"], tools_raw)
    return Catalog(tools=tools)


__all__ = ["Catalog", "Tool", "load_catalog", "CatalogError", "ToolboxError",
           "PLACEHOLDER_TYPES", "placeholders_of", "DEFAULT_CATALOG", "TIER_REFUSED",
           "parse_http_methods", "parse_scan_modes", "HTTP_METHODS"]
