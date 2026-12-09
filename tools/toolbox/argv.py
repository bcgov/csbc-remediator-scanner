"""Build an argv list only from a catalog template and typed values.

The model or the CLI user may only supply typed values. Code fills the exact
template. No shell is used, so a value is one literal argument or a refusal.
Error messages name a placeholder and a reason. They never echo a value.
"""

from __future__ import annotations

import re

from .catalog import OPENAPI_TOKEN, PLACEHOLDER_TYPES, Tool, placeholders_of
from .denylist import first_denied
from .errors import ArgvError
from .scope import ApprovedScope, route_allows
from .targets import parse_port, parse_url, validate_host

MAX_VALUE_LENGTH = 2048
_SHELL_META = frozenset(";|&$`\\<>(){}!*\"'^#")
_PORT_LIST = re.compile(r"^[1-9][0-9]{0,4}(?:,[1-9][0-9]{0,4})*$")
_INT_TEXT = re.compile(r"^(?:0|[1-9][0-9]{0,9})$")
_SPIDER_MINUTES = (1, 10)


def _scan(name, value):
    """Generic text checks that apply before any typed check."""
    if not isinstance(value, str):
        raise ArgvError(f"{name}: must be a string")
    if not value:
        raise ArgvError(f"{name}: must not be empty")
    if len(value) > MAX_VALUE_LENGTH:
        raise ArgvError(f"{name}: value is too long")
    for char in value:
        if ord(char) < 33 or ord(char) == 127:
            raise ArgvError(f"{name}: white space or control characters are not allowed")
        if ord(char) > 126:
            raise ArgvError(f"{name}: only ASCII characters are allowed")
        if char in _SHELL_META:
            raise ArgvError(f"{name}: shell metacharacters are not allowed")
    if value.startswith("-"):
        raise ArgvError(f"{name}: a leading dash (option-looking value) is not allowed")


def _integer(name, value, low, high):
    if type(value) is bool:
        raise ArgvError(f"{name}: must be an integer")
    if type(value) is str:
        _scan(name, value)
        if not _INT_TEXT.fullmatch(value):
            raise ArgvError(f"{name}: must be a plain decimal integer")
        value = int(value)
    if type(value) is not int:
        raise ArgvError(f"{name}: must be an integer")
    if high < low:
        raise ArgvError(f"{name}: no value is allowed by the limits")
    if not low <= value <= high:
        raise ArgvError(f"{name}: outside the allowed range {low} to {high}")
    return str(value)


def _seconds_cap(tool, scope):
    return min(tool.limits["max_seconds"], scope.limits["max_seconds"])


def _rate_cap(tool, scope):
    rate = tool.limits.get("max_packets_per_second") or tool.limits.get("max_requests_per_second")
    if scope.limits.get("max_rate"):
        rate = min(rate, scope.limits["max_rate"])
    return rate


def _same_origin(name, parsed, scope):
    if scope.url is None:
        raise ArgvError(f"{name}: the approval names no URL")
    for key in ("scheme", "host", "port"):
        if parsed[key] != scope.url[key]:
            raise ArgvError(f"{name}: {key} is outside the approved target")
    if not route_allows(scope, parsed["path"]):
        raise ArgvError(f"{name}: path is outside the approved route")


def validate_value(name, value, tool: Tool, scope: ApprovedScope):
    """Validate one value by placeholder type. Return the argv text."""
    if name not in PLACEHOLDER_TYPES:
        raise ArgvError("free-form placeholder refused")
    if name == "target_host":
        _scan(name, value)
        _kind, host = validate_host(value)
        if host != scope.host:
            raise ArgvError(f"{name}: outside the approved target")
        return host
    if name in ("target_url", "openapi_url"):
        _scan(name, value)
        _same_origin(name, parse_url(value), scope)
        return value
    if name == "http_methods":
        if value != _methods(scope):
            raise ArgvError(f"{name}: not allowed for this approval")
        return value
    if name == "port_list":
        _scan(name, value)
        if not _PORT_LIST.fullmatch(value):
            raise ArgvError(f"{name}: must be a comma list of ports")
        ports = [parse_port(p) for p in value.split(",")]
        if len(set(ports)) != len(ports):
            raise ArgvError(f"{name}: duplicate port")
        if len(ports) > tool.limits["max_ports"]:
            raise ArgvError(f"{name}: too many ports for this tool")
        if any(p not in scope.ports for p in ports):
            raise ArgvError(f"{name}: a port is outside the approved ports")
        return ",".join(str(p) for p in ports)
    if name == "max_rate":
        return _integer(name, value, 1, _rate_cap(tool, scope))
    if name == "host_timeout_s":
        return _integer(name, value, 1, _seconds_cap(tool, scope))
    if name == "max_minutes":
        return _integer(name, value, 1, _seconds_cap(tool, scope) // 60)
    if name == "spider_minutes":
        return _integer(name, value, *_SPIDER_MINUTES)
    raise ArgvError("placeholder has no validator")  # pragma: no cover


def _methods(scope):
    """Schemathesis method filter: GET only through an OC tunnel, every method in the Docker sandbox."""
    return "GET" if scope.oc_tunnel else "[A-Z]+"


def default_values(tool: Tool, scope: ApprovedScope):
    """Values the approval already fixes. Other values need an explicit setting."""
    values = {}
    names = tool.placeholders()
    if "target_host" in names:
        values["target_host"] = scope.host
    if "target_url" in names and scope.url is not None:
        u = scope.url
        values["target_url"] = f"{u['scheme']}://{u['host']}:{u['port']}{u['path']}"
    if "openapi_url" in names and scope.url is not None:
        u = scope.url
        values["openapi_url"] = f"{u['scheme']}://{u['host']}:{u['port']}{u['path']}"
    if "http_methods" in names:
        values["http_methods"] = _methods(scope)
    if "port_list" in names:
        values["port_list"] = ",".join(str(p) for p in scope.ports)
    if "max_rate" in names:
        values["max_rate"] = _rate_cap(tool, scope)
    if "host_timeout_s" in names:
        values["host_timeout_s"] = _seconds_cap(tool, scope)
    if "max_minutes" in names:
        values["max_minutes"] = max(1, _seconds_cap(tool, scope) // 60)
    return values


def build_argv(tool: Tool, scope: ApprovedScope, values):
    """Fill the template with validated values. Return the final argv list."""
    if not isinstance(values, dict):
        raise ArgvError("values: must be an object")
    template = tool.template
    names = placeholders_of(template)
    if set(values) - set(names):
        raise ArgvError("values: an extra argument is not accepted")
    missing = [n for n in names if n not in values]
    if missing:
        raise ArgvError(f"values: missing value for {missing[0]}")
    checked = {n: validate_value(n, values[n], tool, scope) for n in names}
    argv = [re.sub(r"\{([^{}]*)\}", lambda m: checked[m.group(1)], token) for token in template]
    check_final_argv(tool, argv)
    return argv


def _openapi_ok(token, fixed):
    """The OPENAPI_TOKEN filled with one plain value: no space, no leading dash in the value."""
    head = OPENAPI_TOKEN.split("{")[0]
    rest = token[len(head):]
    return fixed == OPENAPI_TOKEN and token.startswith(head) and rest and not rest.startswith("-") \
        and not any(ord(c) < 33 or ord(c) > 126 or c in _SHELL_META for c in rest)


def check_final_argv(tool: Tool, argv):
    """Final gate: shape, fixed tokens, no option-looking values, deny list."""
    template = tool.template
    if not isinstance(argv, (list, tuple)) or len(argv) != len(template):
        raise ArgvError("argv: no extra argument is accepted")
    if argv[0] != template[0]:
        raise ArgvError("argv: the program is fixed by the template")
    for token, fixed in zip(argv, template):
        if not isinstance(token, str) or not token or "\0" in token \
                or "\n" in token or "\r" in token:
            raise ArgvError("argv: invalid token")
        if fixed == token:
            continue
        if "{" not in fixed:
            raise ArgvError("argv: a fixed token was changed")
        if token.startswith("-") and not _openapi_ok(token, fixed):
            raise ArgvError("argv: a value looks like an option")
    hit = first_denied(argv, tool.deny_list, tool.literals())
    if hit is not None:
        raise ArgvError(f"argv: holds a deny-list flag ({hit[1]})")
    return list(argv)
