import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from runtime import copilot_json, report_models  # noqa: E402


class ModelsUsedTests(unittest.TestCase):
    def test_parse_returns_text_and_real_model(self):
        out = "\n".join(json.dumps(e) for e in (
            {"type": "session.start", "data": {"selectedModel": "auto"}},
            {"type": "assistant.message", "data": {"content": '{"a": 1}', "model": "claude-sonnet-5.5"}}))
        self.assertEqual(copilot_json.parse(out + "\nnot json"), ('{"a": 1}', "claude-sonnet-5.5"))

    def test_report_line_per_model_with_calls(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "r.sqlite3"
            con = sqlite3.connect(db)
            con.execute("CREATE TABLE events (task_id, sequence, kind, message)")
            for i, d in enumerate(({"planner": "copilot", "model": "auto", "models": ["claude-sonnet-5.5"] * 2, "calls": 2},
                                   {"planner": "copilot", "model": "auto", "models": ["claude-sonnet-5.5"], "calls": 1})):
                con.execute("INSERT INTO events VALUES ('t', ?, 'planner_run', ?)", (i, json.dumps(d)))
            con.commit()
            con.close()
            self.assertEqual(report_models.lines(db, "t"),
                             ["- role: planner; provider: GitHub Copilot; model: claude-sonnet-5.5; calls: 3"])


if __name__ == "__main__":
    unittest.main()
