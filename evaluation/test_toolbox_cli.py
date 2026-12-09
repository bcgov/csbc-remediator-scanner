from datetime import datetime
import io
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.toolbox.cli import main  # noqa: E402
NOW = datetime.fromisoformat("2026-11-19T01:00:00+00:00")


class ToolboxCliTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.approval = self.root / "approval.json"
        self.approval.write_text((ROOT / "test" / "toolbox" / "approval-nmap.json").read_text())
        self.approval.chmod(0o600)

    def run_main(self, *extra, runner=None):
        args = ["run", "nmap_connect_scan", "--approval", str(self.approval), "--out", str(self.root / "o"), *extra]
        out, err = io.StringIO(), io.StringIO()
        code = main(args, runner=runner, clock=lambda: NOW, decisions_dir=self.root,
                    stdout=out, stderr=err)
        return code, out.getvalue(), err.getvalue()

    def test_real_run_stops_at_the_image_gate_before_the_runner(self):  # cli.py:119; gate.py:75-79
        code, out, err = self.run_main(runner=self.fail)
        self.assertEqual((code, out), (2, ""))
        self.assertIn("image gate", err)


if __name__ == "__main__":
    unittest.main()
