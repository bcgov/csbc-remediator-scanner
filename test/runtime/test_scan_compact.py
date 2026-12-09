"""A 5000-hit scan result must fit the write-back limit instead of blocking the task."""

import json
import unittest

from runtime import signal_coverage, source_verify
from runtime.capability_scan_results import _scan_result
from runtime.contracts import encode_json
from runtime.finding_rating import findings
from tools.task_report_findings import collapse
from runtime.store_constants import WRITEBACK_MAX_BYTES
from runtime.store_result_checks import ResultChecksMixin


class BigScanResult(unittest.TestCase):
    def test_5000_hits_fit_and_keep_top_severity(self):
        sev = ("info", "low", "medium", "high")
        signals = [{"kind": "x", "name": f"rule-{i % 40}", "tool_severity": sev[i % 4], "location": f"src/f{i}.py:{i}",
                    "evidence_sha": "a" * 64} for i in range(5000)]
        normalized = {"toolrun": {"tool": "semgrep_src"}, "reason_code": "candidate_signals",
                      "records": {"assets": [], "signals": signals, "counts": {"signals": 5000}}}
        result = _scan_result("h", "h:tool", "semgrep_src: 5000 signal(s)", normalized)
        body = ResultChecksMixin._checked_result(result)
        print("write-back bytes:", len(body.encode()), "of", WRITEBACK_MAX_BYTES)
        records = json.loads(result["evidence"])["records"]
        self.assertTrue(all(s["tool_severity"] == "high" for s in records["signals"]))
        self.assertEqual(len(records["signals"]) + records["signal_summary"]["aggregated"], 5000)
        self.assertEqual(records["counts"]["signals"], 5000)

    def test_serialized_writeback_fits_and_every_rule_stays_listed(self):
        signals = [{"kind": "x", "name": 'rule "q"\\ id' + str(i % 300), "tool_severity": "low", "location": 'a"\\b' * 20 + str(i)}
                   for i in range(3000)]
        normalized = {"reason_code": "candidate_signals", "records": {"assets": [], "signals": signals}}
        result = _scan_result("h", "h:tool", "t", normalized)
        self.assertLessEqual(len(encode_json(result).encode()), WRITEBACK_MAX_BYTES)
        graph = {"exploration": {"nodes": [{"kind": "fact", "payload": {"phase": "scan", "evidence": result["evidence"]}}]}}
        self.assertEqual(len(signal_coverage.signals(graph)), 300)


class EvidenceIdentity(unittest.TestCase):
    def test_line_needs_vulnerable_text_not_just_an_existing_line(self):
        from unittest import mock
        source = {"kind": "line", "path": "a.py", "line": 1, "contains": ""}
        with mock.patch.object(source_verify, "_git", return_value="anything\n"):
            self.assertEqual(source_verify._check("r", source, "c")[0], "not_reproduced")
            self.assertEqual(source_verify._check("r", dict(source, contains="any"), "c")[0], "confirmed")

    def test_dependency_version_is_an_exact_token(self):
        def git(*args):
            return "package-lock.json\n" if args[1] == "ls-tree" else '"lodash": "1.2.3"\n'
        from unittest import mock
        with mock.patch.object(source_verify, "_git", side_effect=git):
            dep = {"kind": "dependency", "package": "lodash", "version": "1.2"}
            self.assertEqual(source_verify._check("r", dep, "c")[0], "not_reproduced")
            self.assertEqual(source_verify._check("r", dict(dep, version="1.2.3"), "c")[0], "confirmed")

    def test_same_class_different_endpoint_stays_two_findings(self):
        def node(route):
            ev = {"tags": {"cwe": "89"}, "garage": {"recipe_ref": "sqli", "checks": [{"path": route}]}}
            return {"kind": "fact", "label": "SQL injection", "payload": {"verdict": "confirmed", "phase": "verification", "evidence": json.dumps(ev)}}
        self.assertEqual(len(findings([node("/a"), node("/b"), node("/a")])), 2)

    def test_collapse_keys_on_issue_not_recommendation(self):
        v = lambda cls, loc: {"cls": cls, "cwe": 89, "loc": loc, "status": "confirmed", "rec": "Fix it", "ref": cls + (loc or "")}
        kept = collapse([v("sqli", "/a"), v("sqli", "/b"), v("sqli", "/a"), v("xss", "/a")], [])
        self.assertEqual(len(kept), 3)


if __name__ == "__main__":
    unittest.main()
