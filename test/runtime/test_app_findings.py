import tempfile
import unittest
from pathlib import Path
from unittest import mock

from runtime import app_findings

CONTEXT = """# Context
## What the internet reaches
| # | Path | Status | Source |
|---|---|---|---|
| 1 | /debug-ui | 301 | src/Startup.cs:64 (redirect) |
## Do the runtimes
| # | Product | Cycle | Version | Date | Support |
|---|---|---|---|---|---|
| 1 | dotnet | 8 | 8.0.1 (x) | - | ENDED: eol |
"""
VULNS = "| 1 | x | Newtonsoft.Json | 12.0 | a | b | c | CVE-2024-21907 |\n"
THREAT = "## Purpose\nHousing records API.\n"


def use_synthetic_knowledge(case, files):
    tmp = tempfile.TemporaryDirectory()
    case.addCleanup(tmp.cleanup)
    for rel, text in files.items():
        path = Path(tmp.name) / "knowledge" / "apps" / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    patcher = mock.patch.object(app_findings.layer_proxy, "ROOT", Path(tmp.name))
    patcher.start()
    case.addCleanup(patcher.stop)


class AppFindingsTests(unittest.TestCase):
    def setUp(self):
        use_synthetic_knowledge(self, {"example-service/discovered/missing-x-content-type-options.md": "# Missing X-Content-Type-Options",
                                       "oc-example-service/discovered/missing-csp.md": "# Missing CSP"})

    def test_docker_and_oc_read_the_same_example_knowledge(self):
        with mock.patch.object(app_findings.layer_proxy, "check", return_value={"verdict": "allow"}):
            summary, _ = app_findings.known("oc-example-service")
        self.assertIn("knowledge/apps/example-service/discovered/missing-x-content-type-options.md allow", summary)
        self.assertIn("knowledge/apps/oc-example-service/discovered/missing-csp.md allow", summary)

    def test_opencve_failure_is_text_and_bad_id_is_not_fetched(self):
        with mock.patch.object(app_findings.urllib.request, "urlopen", side_effect=OSError):
            self.assertIn("lookup failed", app_findings.opencve("CVE-2021-44228"))
            self.assertIn("invalid id", app_findings.opencve("../x"))


class AppContextTests(unittest.TestCase):
    def setUp(self):
        use_synthetic_knowledge(self, {"example-service/context/CONTEXT.md": CONTEXT, "example-service/context/deps/vulnerabilities.md": VULNS,
                                       "example-service/context/threat-model.md": THREAT, "example-service/context/probes/code-paths.tsv": "/debug-ui\tx\n"})

    def test_oc_copy_reads_example_context_through_the_door(self):
        from runtime import app_context
        with mock.patch.object(app_context.layer_proxy, "check", return_value={"verdict": "allow"}):
            text, read, _ = app_context.summary("oc-example-service")
        self.assertIn("scan target stays the lab/OC copy", text)
        self.assertIn("knowledge/apps/example-service/context/threat-model.md allow", read)

    def test_context_summary_keeps_high_value_lines_with_source(self):
        from runtime import app_context
        with mock.patch.object(app_context.layer_proxy, "check", return_value={"verdict": "allow"}):
            text = app_context.summary("example-service")[0]
        for needle in ("/debug-ui 301 (Startup.cs:64)", "dotnet 8", "ENDED", "[deps/vulnerabilities.md]", "[threat-model.md] §Purpose", "[probes/code-paths.tsv]"):
            self.assertIn(needle, text)
        self.assertLess(len(text), 4000)

    def test_denied_context_is_not_read(self):
        from runtime import app_context
        with mock.patch.object(app_context.layer_proxy, "check", return_value={"verdict": "deny"}):
            self.assertEqual(app_context.summary("example-service")[0], "")

    def test_real_hosts_are_refused(self):
        from runtime import real_target
        from runtime.contracts import RuntimeFault
        for bad in ("https://api-example-ns-example-prod.apps.cluster.example.com", "db.prod.example.com", "ns-example-prod-dev"):
            with self.assertRaises(RuntimeFault):
                real_target.refuse({"url": bad})
        real_target.refuse({"lab_container": "example-service", "namespace": "ns-example-dev"}, {"mode": "baseline"})


if __name__ == "__main__":
    unittest.main()
