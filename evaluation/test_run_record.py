from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.run_record import redact  # noqa: E402


class RunRecordTests(unittest.TestCase):
    def test_redact_hides_secrets_urls_and_addresses(self):  # run_record.py:56-79
        text = redact("password=hunter2 see https://x.test/a from 10.0.0.1 Bearer abc123")
        for leaked in ("hunter2", "https://", "10.0.0.1", "abc123"):
            self.assertNotIn(leaked, text)



if __name__ == "__main__":
    unittest.main()
