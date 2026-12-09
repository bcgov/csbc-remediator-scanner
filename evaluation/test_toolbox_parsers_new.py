import dataclasses
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.toolbox.catalog import load_catalog  # noqa: E402
from tools.toolbox.errors import ParserError, RunnerError  # noqa: E402
from tools.toolbox.parsers import parse_or_unavailable  # noqa: E402
from tools.toolbox.runner import build_plan  # noqa: E402
from tools.toolbox.scope import parse_approval  # noqa: E402

SHA = "a" * 64
FIXTURES = {
    "parser.semgrep_json.v1": (json.dumps({"results": [{"check_id": "r1", "path": "a.cs", "start": {"line": 7},
        "extra": {"severity": "ERROR", "metadata": {"cwe": ["CWE-89: SQLi"]}}}]}), "a.cs:7", 89, []),
    "parser.trivy_json.v1": (json.dumps({"Results": [{"Target": "p.lock", "Vulnerabilities": [
        {"VulnerabilityID": "CVE-2024-12345", "PkgName": "x", "InstalledVersion": "1", "Severity": "HIGH",
         "CweIDs": ["CWE-79"]}]}]}), "p.lock:x@1", 79, ["CVE-2024-12345"]),
    "parser.osv_json.v1": (json.dumps({"results": [{"source": {"path": "/src/package-lock.json"}, "packages": [
        {"package": {"name": "y"}, "vulnerabilities": [{"id": "GHSA-1", "aliases": ["CVE-2023-0001"]}]}]}]}),
        "/src/package-lock.json:y", None, ["CVE-2023-0001"]),
    "parser.gitleaks_json.v1": (json.dumps([{"RuleID": "aws", "File": "c.env", "StartLine": 3, "Secret": "REDACTED",
        "Match": "SECRETVALUE"}]), "c.env:3", 798, []),
    "parser.nuclei_jsonl.v1": (json.dumps({"template-id": "t", "matched-at": "https://h/x", "info": {
        "name": "Exposed", "severity": "medium", "classification": {"cve-id": ["CVE-2022-1111"], "cwe-id": ["CWE-200"]}}}),
        "https://h/x", 200, ["CVE-2022-1111"]),
    "parser.schemathesis_junit.v1": ('<testsuites><testsuite><testcase name="GET /a"><failure message="500"/>'
        '</testcase></testsuite></testsuites>', "GET /a", None, []),
}


class NewParserTests(unittest.TestCase):
    def test_each_parser_gives_located_signal(self):
        for pid, (text, location, cwe, cves) in FIXTURES.items():
            out = parse_or_unavailable(pid, text.encode(), 1_000_000)
            sig = out["signals"][0]
            self.assertEqual((sig["location"], sig["cwe"], sig["cve_ids"]), (location, cwe, cves), pid)
            self.assertEqual(len(sig["evidence_sha"]), len(SHA))
            self.assertNotIn("SECRETVALUE", json.dumps(out))

    def test_garbage_is_unavailable(self):
        for pid in FIXTURES:
            self.assertEqual(parse_or_unavailable(pid, b"{not", 100)["status"], "unavailable")

    def test_catalog_tools_run_with_read_only_mounts(self):
        scope = parse_approval(json.loads((ROOT / "test" / "toolbox" / "approval-nmap.json").read_text()))
        with self.assertRaises(RunnerError):  # no approved source scope: no source mount
            build_plan(load_catalog().get("semgrep_src"), scope, load_catalog().get("semgrep_src").template,
                       digest="sha256:" + SHA, out_dir="/tmp/csbc-toolbox-x/o")
        scope = dataclasses.replace(scope, identity_ref="source:example-service")
        for tid in ("nuclei_templates", "trivy_image", "trivy_fs", "semgrep_src", "gitleaks_src", "osv_scanner_src"):
            tool = load_catalog().get(tid)
            self.assertTrue(tool.loadable)
            self.assertEqual(tool.parser_validation, "fixture_validated")
            if "{" in "".join(tool.template):
                continue
            plan = build_plan(tool, scope, tool.template, digest="sha256:" + SHA, out_dir="/tmp/csbc-toolbox-x/o")
            self.assertTrue(any(m.endswith(",readonly") for m in plan.docker_argv), tid)
            self.assertTrue(any(m.endswith("target=/src,readonly") for m in plan.docker_argv)
                            or tid in ("nuclei_templates", "trivy_image"))


if __name__ == "__main__":
    unittest.main()
