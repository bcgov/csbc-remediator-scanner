import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from runtime import context_routes, finding_rating


class ContextRoutesTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        probes = Path(tmp.name) / "knowledge" / "apps" / "example-service" / "context" / "probes"
        probes.mkdir(parents=True)
        (probes / "code-paths.tsv").write_text("/debug-ui\tStartup.cs:64\n", encoding="utf-8")
        patcher = mock.patch.object(context_routes.layer_proxy, "ROOT", Path(tmp.name))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_code_paths_extend_portfolio_routes_when_allowed(self):
        with mock.patch.object(context_routes.layer_proxy, "check", return_value={"verdict": "allow"}):
            paths = [r["path"] for r in context_routes.candidate("example-service")]
        self.assertIn("/debug-ui", paths)
        self.assertEqual(len(paths), len(set(paths)))

    def test_denied_code_paths_leave_only_portfolio_routes(self):
        with mock.patch.object(context_routes.layer_proxy, "check", return_value={"verdict": "deny"}):
            self.assertNotIn("/debug-ui", [r["path"] for r in context_routes.candidate("example-service")])

    def test_same_issue_and_cwe_is_one_finding(self):
        def node(cwe):
            return {"kind": "finding", "label": "Missing header", "payload": {"evidence": json.dumps({"tags": {"cwe": cwe}})}}
        self.assertEqual(len(finding_rating.findings([node("693"), node("693"), node("200")])), 2)


if __name__ == "__main__":
    unittest.main()
