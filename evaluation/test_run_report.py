from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools import run_report as rr  # noqa: E402


class RunReportTests(unittest.TestCase):
    def setUp(self):
        rr.reset_scan_budget()  # run_report.py:147

    def test_text_refuses_secret_control_empty_and_certification_claims(self):  # run_report.py:160,324-337
        for bad in ("password=hunter2", "bad\x00text", "   ", 5, "This app is OWASP compliant."):
            with self.assertRaises(rr.ReportError):
                rr._text(bad, "summary")


if __name__ == "__main__":
    unittest.main()
