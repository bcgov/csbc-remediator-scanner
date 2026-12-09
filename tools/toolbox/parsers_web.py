"""Parsers for web scanners: nuclei (JSONL) and schemathesis (JUnit XML)."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET

from .errors import ParserError
from .parsers_src import cwe_number, record, signal


def parse_nuclei_jsonl(data, max_bytes=4_194_304):
    if len(data) > max_bytes:
        raise ParserError("input is too large")
    out = []
    for line in data.decode("utf-8", "replace").splitlines():
        if not line.strip():
            continue
        try:
            f = json.loads(line)
        except ValueError:
            raise ParserError("malformed JSONL") from None
        if not isinstance(f, dict) or "template-id" not in f:
            raise ParserError("not a nuclei finding")
        info = f.get("info") or {}
        cls = info.get("classification") or {}
        cves = cls.get("cve-id") or []
        out.append(signal("template_match", info.get("name") or f["template-id"],
                          info.get("severity"), f.get("matched-at") or f.get("host"),
                          {k: f.get(k) for k in ("template-id", "matched-at", "matcher-name")},
                          cwe_number(cls.get("cwe-id")), cves if isinstance(cves, list) else [cves]))
    return record("parser.nuclei_jsonl.v1", data, out)


def parse_schemathesis_junit(data, max_bytes=4_194_304):
    if len(data) > max_bytes or b"<!DOCTYPE" in data or b"<!ENTITY" in data:
        raise ParserError("input refused")
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        raise ParserError("malformed XML") from None
    if root.tag not in ("testsuites", "testsuite"):
        raise ParserError("not a JUnit report")
    out = []
    for case in root.iter("testcase"):
        for bad in list(case.findall("failure")) + list(case.findall("error")):
            name = case.get("name") or "operation"
            out.append(signal("api_contract", bad.get("message") or name, "medium", name,
                              {"name": name, "message": bad.get("message")}))
    return record("parser.schemathesis_junit.v1", data, out)
