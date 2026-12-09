from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from runtime import capabilities  # noqa: E402
from runtime.contracts import RuntimeFault  # noqa: E402

TASK = {"id": "t1", "fixture": "access-control-gap", "target": {"lab_container": "lab-a"}}


class CapabilitiesTests(unittest.TestCase):
    def test_scan_scope_needs_a_lab_container(self):  # capability_base.py:53-56
        with self.assertRaises(RuntimeFault):
            capabilities.approval_scope("scan_nmap", {"id": "t1"})


if __name__ == "__main__":
    unittest.main()
