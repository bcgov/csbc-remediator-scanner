from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from runtime import fixtures  # noqa: E402
from runtime.contracts import RuntimeFault  # noqa: E402
from runtime.store import Store  # noqa: E402

GOAL = {"goal": "Check it", "app": "demo-lab", "fixture": "access-control-gap", "planner": "demo"}


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.store = Store(Path(temporary.name) / "runtime")
        self.addCleanup(self.store.close)

    def test_fixture_verdicts(self):  # fixtures.py:27-44
        self.assertEqual(fixtures.execute("evaluate_fixture", "access-control-gap")["verdict"], "synthetic_gap")
        self.assertEqual(fixtures.execute("evaluate_fixture", "access-control-fixed")["verdict"], "synthetic_pass")
        with self.assertRaises(RuntimeFault):
            fixtures.execute("evaluate_fixture", "unknown")


if __name__ == "__main__":
    unittest.main()
