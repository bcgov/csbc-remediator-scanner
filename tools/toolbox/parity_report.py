"""Parity report: run a fixed corpus of approval documents through the Python and Rust gates.

    python3 -m tools.toolbox.parity_report [--out FILE]

Exit 0: no verdict disagreement. 1: at least one verdict disagreement. 2: Rust binary missing.
Writes nothing except --out. The corpus is deterministic: one mutation per document.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys

from .rust_gate import DEFAULT_BINARY, python_check, rust_check

NOW = "2026-01-01T00:30:00Z"
RUN_ID = "csbc-corpus-0123456789abcdef0123456789abcdef"
NMAP, ZAP = "nmap_connect_scan", "zap_baseline"


def _base(tool):
    doc = {
        "schema_version": 1, "run_id": RUN_ID, "tool": tool,
        "target": {"host": "lab.test", "ports": [8080]}, "route": "n/a", "method": "n/a",
        "data_class": "synthetic", "identity_ref": "none",
        "limits": {"max_seconds": 120, "max_rate": 10, "max_output_bytes": 524288},
        "approver": "corpus-operator", "issued_at": "2026-01-01T00:00:00Z",
        "expires_at": "2026-01-01T01:00:00Z", "approvals": ["recon_connectivity_approval"],
        "placeholder": True, "network_class": "private", "lab_container": "csbc-lab",
    }
    if tool == ZAP:
        doc["target"] = {"url": "http://lab.test:8080/"}
        doc["route"], doc["method"] = "/", "GET"
        doc["limits"] = {"max_seconds": 600, "max_requests_total": 200, "max_output_bytes": 2097152}
    return doc


def _set(path, value):
    def apply(doc):
        node = doc
        for key in path[:-1]:
            node = node[key]
        node[path[-1]] = value
    return apply


def _drop(key):
    return lambda doc: doc.pop(key)


def _nest(depth):
    def apply(doc):
        node = leaf = {}
        for _ in range(depth):
            leaf["x"] = {}
            leaf = leaf["x"]
        doc["extra_nested"] = node
    return apply


def _mutations(tool):
    """(label, mutator) pairs, each changing exactly one thing."""
    host = ["target", "host"]
    limits = ["limits"]
    items = [
        ("valid", lambda doc: None),
        ("placeholder false", _set(["placeholder"], False)),
        ("missing approver", _drop("approver")),
        ("missing limits", _drop("limits")),
        ("missing lab_container ok", _drop("lab_container")),
        ("missing network_class", _drop("network_class")),
        ("extra field", _set(["surprise"], 1)),
        ("wrong type run_id", _set(["run_id"], 7)),
        ("wrong type ports", _set(["target", "ports"], "8080") if tool == NMAP else _set(["target", "url"], 5)),
        ("wrong type limit string", _set(limits + ["max_seconds"], "120")),
        ("wrong type limit bool", _set(limits + ["max_seconds"], True)),
        ("wrong type placeholder", _set(["placeholder"], "true")),
        ("schema_version 2", _set(["schema_version"], 2)),
        ("expired", _set(["expires_at"], "2026-01-01T00:10:00Z")),
        ("not yet valid", _set(["issued_at"], "2026-01-01T00:45:00Z")),
        ("expires before issued", _set(["expires_at"], "2025-12-31T23:00:00Z")),
        ("validity over 24h", _set(["expires_at"], "2026-01-03T00:00:00Z")),
        ("bad timestamp", _set(["issued_at"], "2026-01-01 00:00:00")),
        ("wrong tool", _set(["tool"], ZAP if tool == NMAP else NMAP)),
        ("unknown tool", _set(["tool"], "no_such_tool")),
        ("wrong run_id", _set(["run_id"], "csbc-other-run")),
        ("bad run_id chars", _set(["run_id"], "run id;rm")),
        ("method POST", _set(["method"], "POST")),
        ("method lowercase get", _set(["method"], "get")),
        ("route with ..", _set(["route"], "/a/../b")),
        ("route empty", _set(["route"], "")),
        ("data_class production", _set(["data_class"], "production")),
        ("data_class personal", _set(["data_class"], "personal")),
        ("network_class public", _set(["network_class"], "public")),
        ("network_class unknown", _set(["network_class"], "weird")),
        ("identity_ref other", _set(["identity_ref"], "someone")),
        ("approver shell chars", _set(["approver"], "bob; rm -rf /")),
        ("approver backtick", _set(["approver"], "`id`")),
        ("approver too long", _set(["approver"], "a" * 65)),
        ("approver empty", _set(["approver"], "")),
        ("limit max_seconds over cap", _set(limits + ["max_seconds"], 100000)),
        ("limit max_output_bytes over cap", _set(limits + ["max_output_bytes"], 10 ** 9)),
        ("limit zero", _set(limits + ["max_seconds"], 0)),
        ("limit negative", _set(limits + ["max_seconds"], -1)),
        ("limit unknown key", _set(limits + ["max_threads"], 4)),
        ("limit missing required", lambda doc: doc["limits"].pop("max_output_bytes")),
        ("secret-looking approver", _set(["approver"], "sk-AAAAAAAAAAAAAAAAAAAAAAAAAAAA")),
        ("secret-looking lab_container", _set(["lab_container"], "ghp_AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA")),
        ("secret-looking extra in approvals", _set(["approvals"], ["password=hunter2"])),
        ("approvals empty", _set(["approvals"], [])),
        ("approvals unknown kind", _set(["approvals"], ["made_up_approval"])),
        ("lab_container bad", _set(["lab_container"], "Bad Name!")),
        ("huge nesting 50", _nest(50)),
        ("huge nesting 400", _nest(400)),
    ]
    if tool == NMAP:
        items += [
            ("host leading-zero IPv4", _set(host, "010.0.0.1")),
            ("host IPv4-mapped IPv6", _set(host, "::ffff:10.0.0.1")),
            ("host uppercase", _set(host, "LAB.TEST")),
            ("host trailing dot", _set(host, "lab.test.")),
            ("host public IP", _set(host, "8.8.8.8")),
            ("host loopback", _set(host, "127.0.0.1")),
            ("host empty", _set(host, "")),
            ("host with space", _set(host, "lab .test")),
            ("port 0", _set(["target", "ports"], [0])),
            ("port 65536", _set(["target", "ports"], [65536])),
            ("port negative", _set(["target", "ports"], [-1])),
            ("port bool", _set(["target", "ports"], [True])),
            ("port string", _set(["target", "ports"], ["8080"])),
            ("ports list too long", _set(["target", "ports"], list(range(1, 102)))),
            ("ports empty", _set(["target", "ports"], [])),
            ("ports duplicate", _set(["target", "ports"], [80, 80])),
            ("target has url", _set(["target", "url"], "http://lab.test/")),
        ]
    else:
        items += [
            ("url leading-zero IPv4", _set(["target", "url"], "http://010.0.0.1:8080/")),
            ("url IPv4-mapped IPv6", _set(["target", "url"], "http://[::ffff:10.0.0.1]:8080/")),
            ("url uppercase host", _set(["target", "url"], "http://LAB.TEST:8080/")),
            ("url trailing dot", _set(["target", "url"], "http://lab.test.:8080/")),
            ("url userinfo", _set(["target", "url"], "http://u:p@lab.test:8080/")),
            ("url https", _set(["target", "url"], "https://lab.test:8080/")),
            ("url ftp", _set(["target", "url"], "ftp://lab.test/")),
            ("url port 0", _set(["target", "url"], "http://lab.test:0/")),
            ("url port 65536", _set(["target", "url"], "http://lab.test:65536/")),
            ("url public host", _set(["target", "url"], "http://example.com/")),
            ("url with fragment", _set(["target", "url"], "http://lab.test:8080/#x")),
            ("url dotdot path", _set(["target", "url"], "http://lab.test:8080/a/../b")),
            ("url with query secret", _set(["target", "url"], "http://lab.test:8080/?token=abcdef0123456789abcdef")),
            ("limit max_requests_total over cap", _set(limits + ["max_requests_total"], 10 ** 6)),
            ("target has host", _set(["target", "host"], "lab.test")),
        ]
    return items


def _dup_key_raw(tool):
    doc = _base(tool)
    text = json.dumps(doc)
    return text.replace('"placeholder": true', '"placeholder": false, "placeholder": true', 1)


def build_corpus():
    """Deterministic list of (label, tool_id, approval_raw)."""
    corpus = []
    for tool in (NMAP, ZAP):
        for label, mutate in _mutations(tool):
            doc = copy.deepcopy(_base(tool))
            try:
                mutate(doc)
            except (KeyError, TypeError):
                continue
            if label.startswith("huge nesting 400"):
                # Built as raw text: a 400-deep object would trip Python's own encoder recursion.
                raw = json.dumps(_base(tool))[:-1] + ', "extra_nested": ' + '{"x":' * 400 + "{}" + "}" * 400 + "}"
                corpus.append((f"{tool}: {label}", tool, raw))
            else:
                corpus.append((f"{tool}: {label}", tool, doc))
        corpus.append((f"{tool}: duplicate JSON key", tool, _dup_key_raw(tool)))
        corpus.append((f"{tool}: not JSON", tool, "{not json"))
        corpus.append((f"{tool}: JSON array", tool, "[]"))
        corpus.append((f"{tool}: JSON null", tool, "null"))
    return corpus


def _classify(python, rust):
    if python["verdict"] == "allow" and rust["verdict"] == "allow":
        return "both-allow" if python["argv"] == rust["argv"] else "both-allow-different-argv"
    if python["verdict"] == "deny" and rust["verdict"] == "deny":
        return "both-deny-same-reason" if python["reason"] == rust["reason"] else "both-deny-different-reason"
    if rust["verdict"] == "allow":
        return "RUST-ALLOW-PYTHON-DENY"
    return "PYTHON-ALLOW-RUST-DENY"


def run(out):
    if not DEFAULT_BINARY.is_file():
        print(f"Rust binary missing: {DEFAULT_BINARY}", file=sys.stderr)
        return 2
    rows = []
    for label, tool, raw in build_corpus():
        kwargs = {"run_id": RUN_ID, "now": NOW}
        python = python_check(tool, raw, **kwargs)
        rust = rust_check(tool, raw, **kwargs)
        rows.append((label, _classify(python, rust), python, rust))

    counts = {}
    for _, kind, _, _ in rows:
        counts[kind] = counts.get(kind, 0) + 1
    red = [r for r in rows if r[1] == "RUST-ALLOW-PYTHON-DENY"]
    other = [r for r in rows if r[1] == "PYTHON-ALLOW-RUST-DENY"]
    verdict_disagree = len(red) + len(other)

    lines = []
    if red:
        lines.append("RED FLAG: Rust ALLOWS what Python DENIES (dangerous, fix Rust before any use):")
        for label, _, python, rust in red:
            lines.append(f"  !! {label} | python deny {python['kind']}: {python['reason']}")
        lines.append("")
    lines.append(f"{'case':58} {'result':28} python / rust")
    for label, kind, python, rust in rows:
        py = python["verdict"] if python["verdict"] == "allow" else f"deny {python['kind']}"
        ru = rust["verdict"] if rust["verdict"] == "allow" else f"deny {rust['kind']}"
        lines.append(f"{label[:58]:58} {kind:28} {py} / {ru}")
        if kind in ("both-deny-different-reason", "PYTHON-ALLOW-RUST-DENY", "both-allow-different-argv"):
            lines.append(f"    python: {python['reason']}")
            lines.append(f"    rust:   {rust['reason']}")
    lines += [
        "", "Summary",
        f"  total: {len(rows)}",
        f"  both-allow: {counts.get('both-allow', 0)}",
        f"  both-allow-different-argv: {counts.get('both-allow-different-argv', 0)}",
        f"  both-deny-same-reason: {counts.get('both-deny-same-reason', 0)}",
        f"  both-deny-different-reason: {counts.get('both-deny-different-reason', 0)}",
        f"  DISAGREE-on-verdict: {verdict_disagree} "
        f"(rust-allow/python-deny {len(red)}, python-allow/rust-deny {len(other)})",
    ]
    text = "\n".join(lines) + "\n"
    print(text, end="")
    if out:
        with open(out, "w", encoding="utf-8") as handle:
            handle.write(text)
    return 1 if verdict_disagree else 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="parity_report", description=__doc__.splitlines()[0])
    parser.add_argument("--out", help="also write the report to this file")
    return run(parser.parse_args(argv).out)


if __name__ == "__main__":
    sys.exit(main())
