import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("agentic", ROOT / "agentic.py")
agentic = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(agentic)


class LauncherTests(unittest.TestCase):
    def test_greeting_asks_opt_in_without_authorizing_targets(self):  # agentic.py:27-40
        prompt = agentic.greeting_prompt()
        self.assertIn("single session-autonomy opt-in", prompt)
        self.assertIn("not authorization for any target request", prompt)
        self.assertIn("one-session autonomy opt-in", agentic.STARTUP_MESSAGE)


if __name__ == "__main__":
    unittest.main()
