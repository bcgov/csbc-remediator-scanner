from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from verification.copilot_agent import AgentError, FACTS_SCHEMA, validate_facts  # noqa: E402


def facts(**change):
    return {"schema": FACTS_SCHEMA, "run_id": "00000000-0000-4000-8000-000000000001",
            "phase": "baseline", "status": "confirmed",
            "checks": [{"kind": "probe", "outcome": "observed", "http_status": 200}], **change}


class CopilotAgentTests(unittest.TestCase):
    def test_unexpected_key_state_or_check_refused(self):  # copilot_agent.py:47-48,53-54,58-63
        cases = [{"issue_body": "x"}, {"status": "closed"}, {"phase": "live"},
                 {"checks": [{"kind": "probe", "outcome": "observed", "command": "x"}]},
                 {"checks": [{"kind": "probe", "outcome": "observed", "http_status": 99}]}]
        for change in cases:
            with self.assertRaises(AgentError):
                validate_facts(facts(**change))


if __name__ == "__main__":
    unittest.main()
