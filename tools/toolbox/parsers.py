"""Parsers for nmap XML and ZAP baseline JSON.

Every input is untrusted data. Each parser:

* rejects oversized, empty, truncated or malformed input,
* uses the standard library only and rejects XML entity and DTD forms,
* caps nesting depth, element counts and every string length,
* strips control and format characters and escapes markup characters,
* returns bounded normalized records. A tool alert or script result is a
  CANDIDATE SIGNAL only. It is never a finding and never a verdict.

Raw tool text is never stored in a run bundle. Only the bounded normalized
records are.
"""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from ipaddress import ip_address

from .errors import ParserError, clean_text
from .parsers_src import parse_gitleaks_json, parse_osv_json, parse_semgrep_json, parse_trivy_json
from .parsers_web import parse_nuclei_jsonl, parse_schemathesis_junit

NMAP_PARSER_ID = "parser.nmap_xml.v1"
ZAP_PARSER_ID = "parser.zap_json.v1"
RECORD_SCHEMA = 1
CANDIDATE = "candidate_signal"

MAX_XML_DEPTH = 16
MAX_XML_ELEMENTS = 50_000
MAX_JSON_DEPTH = 24
MAX_HOSTS = 16
MAX_PORTS_PER_HOST = 2000
MAX_SCRIPTS_PER_PORT = 20
MAX_HOSTNAMES = 8
MAX_SITES = 8
MAX_ALERTS = 500
MAX_INSTANCES = 50
TEXT_SHORT = 100
TEXT_NAME = 200
TEXT_OUTPUT = 500

_BARE_DOCTYPE = "<!DOCTYPE nmaprun>"
_BANG = re.compile(r"<!(?!--|\[CDATA\[)")
_PI = re.compile(r"<\?([A-Za-z][A-Za-z0-9_.-]*)")
_ENCODING = re.compile(r"^<\?xml[^>]*\bencoding\s*=\s*[\"']([^\"']+)[\"']")
_SCRIPT_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
_PLUGIN_ID = re.compile(r"^[0-9]{1,10}$")
_SERVICE_NAME = re.compile(r"^[a-z0-9][a-z0-9_.+-]{0,31}$")
_PORT_STATES = frozenset({"open", "closed", "filtered", "unfiltered",
                          "open|filtered", "closed|filtered"})
_PROTOCOLS = frozenset({"tcp", "udp", "sctp"})
_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "POST", "PUT", "PATCH", "DELETE"})
_RISK = {"0": "info", "1": "low", "2": "medium", "3": "high"}
_CONFIDENCE = {"0": "false_positive", "1": "low", "2": "medium", "3": "high", "4": "confirmed_by_tool"}
_PATH_TOKEN = re.compile(r'["\\\[\]{}]')


def _unavailable(reason):
    raise ParserError(f"unavailable: {reason}")


def _int_attr(value, low, high):
    if isinstance(value, str) and re.fullmatch(r"[0-9]{1,6}", value):
        number = int(value)
        if low <= number <= high:
            return number
    return None


# ----------------------------------------------------------------- nmap XML

def _check_xml_text(text):
    if "\0" in text:
        _unavailable("NUL character in XML")
    declared = _ENCODING.match(text)
    if declared and declared.group(1).lower().replace("_", "-") not in ("utf-8", "utf8"):
        _unavailable("XML encoding is not UTF-8")
    stripped = text.replace(_BARE_DOCTYPE, "", 1)
    if re.search(r"(?i)<!(?:doctype|entity|element|attlist|notation)", stripped):
        _unavailable("DOCTYPE or entity declarations are not accepted")
    if _BANG.search(stripped):
        _unavailable("markup declaration is not accepted")
    for match in _PI.finditer(stripped):
        if match.group(1) not in ("xml", "xml-stylesheet"):
            _unavailable("processing instruction is not accepted")
    if "&" in text and re.search(r"&(?!(?:amp|lt|gt|quot|apos|#[0-9]{1,7}|#x[0-9A-Fa-f]{1,6});)", text):
        _unavailable("undeclared entity reference")


def _parse_xml_root(data, max_bytes):
    if not isinstance(data, (bytes, bytearray)):
        _unavailable("input is not bytes")
    if not data or not bytes(data).strip():
        _unavailable("empty input")
    if len(data) > max_bytes:
        _unavailable("input is larger than the limit")
    try:
        text = bytes(data).decode("utf-8")
    except UnicodeDecodeError:
        _unavailable("input is not valid UTF-8")
    if text.startswith("﻿"):
        _unavailable("byte order mark is not accepted")
    _check_xml_text(text)
    parser = ET.XMLPullParser(events=("start", "end"))
    depth = count = 0
    root = None
    try:
        for offset in range(0, len(data), 65_536):
            parser.feed(bytes(data[offset:offset + 65_536]))
            for event, element in parser.read_events():
                if event == "start":
                    root = element if root is None else root
                    depth += 1
                    count += 1
                    if depth > MAX_XML_DEPTH or count > MAX_XML_ELEMENTS:
                        _unavailable("XML is too deep or has too many elements")
                else:
                    depth -= 1
        parser.close()
        for event, element in parser.read_events():
            depth += 1 if event == "start" else -1
    except ET.ParseError:
        _unavailable("malformed or truncated XML")
    except (RecursionError, MemoryError):
        _unavailable("XML is too complex")
    if root is None or root.tag != "nmaprun":
        _unavailable("not an nmap XML document")
    return root


def parse_nmap_xml(data, max_bytes=1_048_576):
    """Parse nmap `-oX -` output into bounded normalized records."""
    root = _parse_xml_root(data, max_bytes)
    truncated = False
    assets, services, signals = [], [], []
    hosts = root.findall("host")
    if len(hosts) > MAX_HOSTS:
        truncated = True
    for host in hosts[:MAX_HOSTS]:
        address = None
        for node in host.findall("address"):
            if node.get("addrtype") in ("ipv4", "ipv6"):
                try:
                    address = str(ip_address(node.get("addr", "")))
                except ValueError:
                    continue
                break
        if address is None:
            continue
        names = []
        for node in host.findall("hostnames/hostname")[:MAX_HOSTNAMES]:
            text, cut = clean_text(node.get("name", ""), 253)
            truncated |= cut
            if text:
                names.append(text)
        state = host.find("status")
        state_text = state.get("state") if state is not None else None
        assets.append({"kind": "host", "address": address, "hostnames": names,
                       "state": state_text if state_text in ("up", "down", "unknown") else "unknown"})
        ports = host.findall("ports/port")
        if len(ports) > MAX_PORTS_PER_HOST:
            truncated = True
        for port in ports[:MAX_PORTS_PER_HOST]:
            number = _int_attr(port.get("portid"), 1, 65535)
            protocol = port.get("protocol")
            node = port.find("state")
            pstate = node.get("state") if node is not None else None
            if number is None or protocol not in _PROTOCOLS or pstate not in _PORT_STATES:
                continue
            record = {"address": address, "port": number, "protocol": protocol,
                      "state": pstate, "service": None, "product": None, "version": None}
            service = port.find("service")
            if service is not None:
                name = (service.get("name") or "").lower()
                record["service"] = name if _SERVICE_NAME.fullmatch(name) else None
                for key in ("product", "version"):
                    if service.get(key):
                        record[key], cut = clean_text(service.get(key), TEXT_SHORT)
                        truncated |= cut
            services.append(record)
            scripts = port.findall("script")
            if len(scripts) > MAX_SCRIPTS_PER_PORT:
                truncated = True
            for script in scripts[:MAX_SCRIPTS_PER_PORT]:
                script_id = script.get("id", "")
                if not _SCRIPT_ID.fullmatch(script_id):
                    continue
                text, cut = clean_text(script.get("output", ""), TEXT_OUTPUT)
                truncated |= cut
                signals.append({"classification": CANDIDATE, "kind": "script_output",
                                "address": address, "port": number,
                                "script_id": script_id, "text": text})
    open_ports = sum(1 for s in services if s["state"] == "open")
    return {
        "parser_id": NMAP_PARSER_ID, "schema": RECORD_SCHEMA, "untrusted": True,
        "assets": assets, "services": services, "signals": signals,
        "counts": {"hosts": len(assets), "ports": len(services),
                   "open_ports": open_ports, "signals": len(signals)},
        "truncated": truncated, "input_bytes": len(data),
    }


# ----------------------------------------------------------------- ZAP JSON

def _json_depth_ok(text):
    depth = 0
    in_string = False
    # Walk only the structural characters. Strings are skipped by escape rules.
    for match in _PATH_TOKEN.finditer(text):
        char = match.group()
        if in_string:
            if char == "\\":
                continue
            if char == '"':
                # An odd run of backslashes before the quote escapes it.
                start = match.start() - 1
                slashes = 0
                while start >= 0 and text[start] == "\\":
                    slashes += 1
                    start -= 1
                if slashes % 2 == 0:
                    in_string = False
            continue
        if char == '"':
            in_string = True
        elif char in "[{":
            depth += 1
            if depth > MAX_JSON_DEPTH:
                return False
        elif char in "]}":
            depth -= 1
    return True


def _reject_constant(_name):
    raise ValueError("non-standard JSON constant")


def _load_json(data, max_bytes):
    if not isinstance(data, (bytes, bytearray)):
        _unavailable("input is not bytes")
    if not data or not bytes(data).strip():
        _unavailable("empty input")
    if len(data) > max_bytes:
        _unavailable("input is larger than the limit")
    try:
        text = bytes(data).decode("utf-8")
    except UnicodeDecodeError:
        _unavailable("input is not valid UTF-8")
    if "\0" in text:
        _unavailable("NUL character in JSON")
    if not _json_depth_ok(text):
        _unavailable("JSON is nested too deeply")
    try:
        return json.loads(text, parse_constant=_reject_constant)
    except (ValueError, RecursionError):
        _unavailable("malformed or truncated JSON")


def _list_of_dicts(value, what, limit):
    if value is None:
        return [], False
    if not isinstance(value, list) or not all(isinstance(v, dict) for v in value):
        _unavailable(f"{what} has an unexpected shape")
    return value[:limit], len(value) > limit


def _uri(value):
    if not isinstance(value, str) or not re.match(r"^https?://", value):
        return None
    text, cut = clean_text(value, 500)
    return text, cut


def parse_zap_json(data, max_bytes=4_194_304):
    """Parse a ZAP baseline JSON report into bounded normalized records."""
    document = _load_json(data, max_bytes)
    if not isinstance(document, dict):
        _unavailable("not a ZAP report object")
    sites, truncated = _list_of_dicts(document.get("site"), "site", MAX_SITES)
    if "site" not in document:
        _unavailable("not a ZAP report: no site list")
    assets, signals = [], []
    seen_routes = set()
    alert_budget = MAX_ALERTS
    for site in sites:
        name, cut = clean_text(str(site.get("@name", "")), 253)
        truncated |= cut
        alerts, cut = _list_of_dicts(site.get("alerts"), "alerts", alert_budget)
        truncated |= cut
        alert_budget -= len(alerts)
        for alert in alerts:
            title, cut = clean_text(str(alert.get("name") or alert.get("alert") or ""), TEXT_NAME)
            truncated |= cut
            plugin = str(alert.get("pluginid", ""))
            risk = _RISK.get(str(alert.get("riskcode", "")), "unknown")
            confidence = _CONFIDENCE.get(str(alert.get("confidence", "")), "unknown")
            cwe = _int_attr(str(alert.get("cweid", "")), 1, 99999)
            instances, cut = _list_of_dicts(alert.get("instances"), "instances", MAX_INSTANCES)
            truncated |= cut
            routes = []
            for inst in instances:
                uri = _uri(inst.get("uri"))
                if uri is None:
                    continue
                truncated |= uri[1]
                method = inst.get("method")
                param, cut = clean_text(str(inst.get("param", "")), 64)
                truncated |= cut
                routes.append({"uri": uri[0], "method": method if method in _METHODS else None,
                               "param": param or None})
                key = (uri[0], method if method in _METHODS else None)
                if key not in seen_routes and len(seen_routes) < 1000:
                    seen_routes.add(key)
                    assets.append({"kind": "route", "uri": uri[0],
                                   "method": key[1], "site": name})
            signals.append({
                "classification": CANDIDATE, "kind": "passive_alert",
                "plugin_id": plugin if _PLUGIN_ID.fullmatch(plugin) else None,
                "name": title, "tool_severity": risk, "tool_confidence": confidence,
                "cwe": cwe, "instances": routes,
            })
    return {
        "parser_id": ZAP_PARSER_ID, "schema": RECORD_SCHEMA, "untrusted": True,
        "assets": assets, "services": [], "signals": signals,
        "counts": {"sites": len(sites), "routes": len(assets), "signals": len(signals)},
        "truncated": truncated, "input_bytes": len(data),
    }


PARSERS = {NMAP_PARSER_ID: parse_nmap_xml, ZAP_PARSER_ID: parse_zap_json,
           "parser.nuclei_jsonl.v1": parse_nuclei_jsonl, "parser.trivy_json.v1": parse_trivy_json,
           "parser.semgrep_json.v1": parse_semgrep_json, "parser.gitleaks_json.v1": parse_gitleaks_json,
           "parser.osv_json.v1": parse_osv_json, "parser.schemathesis_junit.v1": parse_schemathesis_junit}


def parse_or_unavailable(parser_id, data, max_bytes):
    """Return normalized records, or {'status': 'unavailable', ...} on any fault."""
    parser = PARSERS.get(parser_id)
    if parser is None:
        return {"status": "unavailable", "reason": "no parser for this tool", "parser_id": parser_id}
    try:
        return parser(data, max_bytes)
    except ParserError as error:
        return {"status": "unavailable", "reason": str(error)[:120], "parser_id": parser_id}
    except Exception:  # fail closed: any parser fault is unavailable
        return {"status": "unavailable", "reason": "parser fault", "parser_id": parser_id}
