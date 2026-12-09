"""Passive tech fingerprint + offline CVE cross-reference (no LLM, no internet).

Usage: python3 tools/toolbox/fingerprint.py URL
"""
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

DB = Path(__file__).with_name("cve_db.json")
HDR = ["Server", "X-Powered-By"]
HDR_RX = r"(nginx|apache|php|express|gunicorn|werkzeug|flask)[/ ]([\d.]+)"
BODY = [
    r"(jquery)[-.\w/]*?[-/v](\d+\.\d+(?:\.\d+)?)",
    r"(bootstrap)[-.\w/]*?[-/v](\d+\.\d+(?:\.\d+)?)",
    r"(angularjs|lodash)[-.\w/]*?[-/v@](\d+\.\d+(?:\.\d+)?)",
    r"(angular)\.js[^\n]{0,20}?v?(\d+\.\d+\.\d+)",
]


def vkey(v):
    return tuple(int(x) for x in re.findall(r"\d+", v))


def detect(headers, body):
    found = {}
    hv = {k.lower(): v for k, v in headers.items()}
    for name in HDR:
        for m in re.finditer(HDR_RX, hv.get(name.lower(), ""), re.I):
            found.setdefault(m.group(1).lower(), m.group(2))
    for rx in BODY:
        for m in re.finditer(rx, body, re.I):
            p = m.group(1).lower()
            p = "angularjs" if p == "angular" else p
            found.setdefault(p, m.group(2))
    return found


def match(found, db):
    out = []
    for prod, ver in sorted(found.items()):
        for e in db:
            if e["product"] == prod and vkey(ver) < vkey(e["fixed"]):
                out.append({
                    "product": prod, "version": ver, "cve": e["cve"],
                    "severity": e["severity"],
                    "remediation": f"upgrade {prod} to >= {e['fixed']}",
                })
    return out


def fingerprint(url, timeout=10):
    req = urllib.request.Request(url, headers={"User-Agent": "fingerprint/1"})
    try:
        r = urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.HTTPError as e:
        r = e  # 3xx/4xx/5xx still carry headers/body
    with r:
        headers = dict(r.headers.items())
        body = r.read(2_000_000).decode("utf-8", "replace")
    found = detect(headers, body)
    return {
        "url": url,
        "components": [{"product": p, "version": v} for p, v in sorted(found.items())],
        "findings": match(found, json.loads(DB.read_text())),
    }


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    print(json.dumps(fingerprint(sys.argv[1]), indent=2))
