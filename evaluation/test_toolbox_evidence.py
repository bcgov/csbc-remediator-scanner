import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.toolbox import evidence  # noqa: E402
from tools.toolbox.catalog import load_catalog  # noqa: E402
from tools.toolbox.errors import EvidenceError  # noqa: E402
from tools.toolbox.parsers import parse_nmap_xml  # noqa: E402
from tools.toolbox.runner import ExecResult, build_plan  # noqa: E402
from tools.toolbox.scope import parse_approval, utc_now  # noqa: E402

FIXTURES = ROOT / "test" / "toolbox"
TOOL = load_catalog().require("nmap_connect_scan")
SCOPE = parse_approval(json.loads((FIXTURES / "approval-nmap.json").read_text()))
PLAN = build_plan(TOOL, SCOPE, ("nmap", "-p", "8080", "127.0.0.1"))
RAW = (FIXTURES / "nmap-ok.xml").read_bytes()
NOW = utc_now()
DONE = ExecResult("completed", 0, b"", 0, 0, False, False)


class ToolboxEvidenceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.out = Path(temporary.name) / "bundle"
        evidence.write_bundle(self.out, tool_id=TOOL.id, scope=SCOPE, plan=PLAN, raw=RAW, started=NOW,
                              finished=NOW, exec_result=DONE, parsed=parse_nmap_xml(RAW))  # evidence.py:263-343
        self.manifest = json.loads((self.out / "manifest.json").read_text())

    def test_a_tool_signal_is_a_candidate_and_never_confirmed(self):  # evidence.py:180-189,225-226
        scenario = self.manifest["scenarios"][0]
        self.assertEqual((scenario["status"], scenario["reason_code"]), ("inconclusive", "candidate_signals"))
        self.assertNotIn("127.0.0.1", (self.out / "evidence/nmap_connect_scan-normalized.json").read_text())
        with self.assertRaises(EvidenceError):
            evidence.build_manifest("t", SCOPE, PLAN, None, {}, "p", NOW, NOW, "confirmed", "x")


if __name__ == "__main__":
    unittest.main()
