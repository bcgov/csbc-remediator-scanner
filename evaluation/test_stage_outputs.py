from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools import stage_outputs as so  # noqa: E402

RUN = "a" * 32


class StageOutputTests(unittest.TestCase):
    def test_output_directory_layout_and_finding_rule(self):  # stage_outputs.py:67-79
        self.assertEqual(so.output_directory("app", RUN, "00_discover", "r0001"),
                         f"pipeline/00_discover/output/app/{RUN}/r0001")
        self.assertEqual(so.output_directory("app", RUN, "02_spec", "r0002", "VULN-1"),
                         f"pipeline/02_spec/output/app/{RUN}/findings/VULN-1/r0002")
        with self.assertRaises(ValueError):
            so.output_directory("app", RUN, "00_discover", "r0001", "VULN-1")
        with self.assertRaises(ValueError):
            so.output_directory("app", RUN, "00_discover", "r0000")


if __name__ == "__main__":
    unittest.main()
