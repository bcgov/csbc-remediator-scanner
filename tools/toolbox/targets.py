"""Strict parsing of one target host or one target URL.

No DNS lookup and no network call happen here. A name is classified by
its text only. The parent must still resolve names and the container network
must still limit egress (see containers/toolbox/README.md).
"""

from __future__ import annotations

import ipaddress
import re

from .errors import ArgvError

_LABEL = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")
_HEX_LABEL = re.compile(r"^0[xX][0-9A-Fa-f]*$")
_URL = re.compile(
    r"^(?P<scheme>https?)://(?P<host>[A-Za-z0-9.-]{1,253}|\[[0-9A-Fa-f:.]{2,45}\])"
    r"(?::(?P<port>[0-9]{1,5}))?(?P<path>/[A-Za-z0-9._~/%-]{0,200})?"
    r"(?:\?(?P<query>[A-Za-z0-9._~%=-]{1,200}))?$")
_QUERY = re.compile(r"^(?P<name>[A-Za-z_][A-Za-z0-9_]{0,63})=(?P<value>[A-Za-z0-9._~%-]{0,128})$")
_ENCODED_DOT_OR_SLASH = re.compile(r"%(?:2e|2f|5c)", re.IGNORECASE)

METADATA_NAMES = frozenset({
    "metadata", "metadata.google.internal", "instance-data",
    "instance-data.ec2.internal", "metadata.azure.com", "metadata.packet.net",
})
METADATA_NETWORKS = tuple(ipaddress.ip_network(n) for n in (
    "169.254.0.0/16", "100.100.100.200/32", "192.0.0.192/32", "fd00:ec2::/32",
    "fe80::/10"))
LAB_SUFFIXES = (".localhost", ".test", ".invalid")
# IPv6 ranges that carry or map an IPv4 address, or that are site-local.
# validate_host refuses them. classify_host unwraps them and takes the worst class.
WRAPPED_NETWORKS = tuple(ipaddress.ip_network(n) for n in (
    "::ffff:0:0/96", "2002::/16", "2001::/32", "64:ff9b::/96", "64:ff9b:1::/48",
    "fec0::/10"))
_CLASS_ORDER = {"public": 0, "private": 1, "metadata": 2}


def parse_ip(text):
    try:
        return ipaddress.ip_address(text)
    except ValueError:
        return None


def validate_host(value, allow_ipv6=False):
    """Return (kind, normalized) for one host or raise ArgvError.

    Refuses CIDR, ranges, lists, wildcards, white space, shell characters,
    decimal, octal and hex address forms, and special addresses.
    """
    if not isinstance(value, str) or not value or len(value) > 253:
        raise ArgvError("target: must be one host name or address")
    if value.startswith("-"):
        raise ArgvError("target: a leading dash is not allowed")
    if not re.fullmatch(r"[A-Za-z0-9.:\[\]-]+", value):
        raise ArgvError("target: characters outside a single host are not allowed")
    bare = value[1:-1] if value.startswith("[") and value.endswith("]") else value
    if ":" in bare:
        ip = parse_ip(bare)
        if ip is None or ip.version != 6 or not allow_ipv6:
            raise ArgvError("target: not a single supported host")
        _refuse_special(ip)
        if _is_wrapped(ip):
            raise ArgvError("target: an IPv6 form that maps or embeds an IPv4 address, or a site-local form, is not allowed")
        return "ipv6", ip.compressed
    if "[" in value or "]" in value:
        raise ArgvError("target: not a single host")
    labels = value.split(".")
    if all(label.isdigit() or _HEX_LABEL.match(label) for label in labels):
        ip = parse_ip(value)
        if ip is None or ip.version != 4 or any(
                len(p) > 1 and p.startswith("0") for p in labels):
            raise ArgvError("target: ambiguous or invalid address form")
        _refuse_special(ip)
        return "ipv4", str(ip)
    if any(not _LABEL.fullmatch(label) for label in labels):
        raise ArgvError("target: not a valid host name")
    if not re.search(r"[A-Za-z]", labels[-1]) or _HEX_LABEL.match(labels[-1]):
        raise ArgvError("target: ambiguous host name")
    return "name", value.lower()


def _refuse_special(ip):
    if ip.is_unspecified or ip.is_multicast or ip.is_reserved \
            or (ip.version == 4 and str(ip) == "255.255.255.255"):
        raise ArgvError("target: not a single unicast host")


def _is_wrapped(ip):
    if ip.version != 6:
        return False
    return any(ip in net for net in WRAPPED_NETWORKS) or 1 < int(ip) < 2 ** 32


def _embedded_v4(ip):
    """Return every IPv4 address that an IPv6 address maps or embeds."""
    if ip.version != 6:
        return []
    found = []
    if ip.ipv4_mapped is not None:
        found.append(ip.ipv4_mapped)
    if ip.sixtofour is not None:
        found.append(ip.sixtofour)
    if ip.teredo is not None:
        found.extend(ip.teredo)
    if ip in ipaddress.ip_network("64:ff9b::/96") or ip in ipaddress.ip_network("64:ff9b:1::/48"):
        found.append(ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF))
    if 1 < int(ip) < 2 ** 32:  # IPv4-compatible form ::a.b.c.d
        found.append(ipaddress.IPv4Address(int(ip)))
    return found


def _classify_ip(ip):
    if any(ip in net for net in METADATA_NETWORKS):
        return "metadata"
    if ip.version == 6 and ip in ipaddress.ip_network("fec0::/10"):
        return "private"  # site-local
    return "public" if ip.is_global else "private"


def classify_host(host):
    """Return 'metadata', 'private' or 'public' from the text of a host.

    An IPv6 address that maps or embeds an IPv4 address gets the worst class
    of the address and of every embedded IPv4 address.
    """
    ip = parse_ip(host.strip("[]"))
    if ip is not None:
        classes = [_classify_ip(ip)] + [_classify_ip(v4) for v4 in _embedded_v4(ip)]
        if _is_wrapped(ip):
            classes.append("private")  # a wrapped form is never plain public
        return max(classes, key=_CLASS_ORDER.__getitem__)
    name = host.lower()
    if name in METADATA_NAMES:
        return "metadata"
    if "." not in name or name == "localhost" or name.endswith(
            LAB_SUFFIXES + (".internal", ".local", ".lan", ".home.arpa")):
        return "private"
    return "public"


def is_bare_name(host):
    """True for a single-label name (no dot) that is not an IP address."""
    return parse_ip(host.strip("[]")) is None and "." not in host


def is_lab_host(host):
    """True for a host the synthetic lab can use.

    Only a loopback IP, the name localhost, and names that end in .test,
    .invalid or .localhost. A bare single-label name is not a lab host: a
    search domain can make it resolve to a real service.
    """
    ip = parse_ip(host.strip("[]"))
    if ip is not None:
        return ip.is_loopback and not _is_wrapped(ip)
    name = host.lower()
    return name == "localhost" or name.endswith(LAB_SUFFIXES)


def parse_port(value):
    if type(value) is str and re.fullmatch(r"[1-9][0-9]{0,4}", value):
        value = int(value)
    if type(value) is not int or not 1 <= value <= 65535:
        raise ArgvError("port: must be an integer from 1 to 65535")
    return value


def parse_url(value, allow_query=False):
    """Return a dict with scheme, host, port, path, query for one http(s) URL."""
    if not isinstance(value, str) or not value or len(value) > 2048:
        raise ArgvError("url: must be a short string")
    if value.startswith("-"):
        raise ArgvError("url: a leading dash is not allowed")
    match = _URL.fullmatch(value)
    if not match:
        raise ArgvError("url: not a plain http or https URL (no user info, fragment or odd characters)")
    _kind, host = validate_host(match["host"], allow_ipv6=True)
    scheme = match["scheme"]
    port = parse_port(match["port"]) if match["port"] else (443 if scheme == "https" else 80)
    path = match["path"] or "/"
    if any(seg in (".", "..") for seg in path.split("/")) or "//" in path \
            or _ENCODED_DOT_OR_SLASH.search(path):
        raise ArgvError("url: path traversal forms are not allowed")
    query = match["query"]
    if query is not None:
        if not allow_query:
            raise ArgvError("url: a query is not allowed here")
        q = _QUERY.fullmatch(query)
        if not q:
            raise ArgvError("url: exactly one name=value query parameter is allowed")
        query = (q["name"], q["value"])
    return {"scheme": scheme, "host": host if _kind != "ipv6" else f"[{host}]",
            "port": port, "path": path, "query": query}
