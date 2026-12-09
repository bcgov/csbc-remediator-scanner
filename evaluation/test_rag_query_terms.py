"""T-310: a hyphenated finding slug must still find chunks (FTS5 reads 'a-b-c' as one phrase)."""
import sqlite3
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import rag_query  # noqa: E402


class RagQueryTermsTests(unittest.TestCase):
    def test_hyphenated_slug_finds_the_cheat_sheet(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "rag.sqlite"
            db = sqlite3.connect(db_path)
            db.execute("CREATE VIRTUAL TABLE chunks USING fts5(source, version, license, path, heading, text)")
            db.execute("INSERT INTO chunks VALUES ('CheatSheetSeries', 'v', 'CC BY-SA 4.0', "
                       "'cheatsheets/Content_Security_Policy_Cheat_Sheet.md', '1. Content-Security-Policy Header', "
                       "'Send a Content-Security-Policy header so the browser blocks injected scripts.')")
            db.commit()
            db.close()
            hits = rag_query.query("missing-security-header 10038", 3, "CheatSheetSeries", db_path=db_path)
            self.assertEqual(1, len(hits))
            self.assertIn("Content_Security_Policy", hits[0]["path"])
            import task_report_refs
            with unittest.mock.patch.object(rag_query, "DB", db_path), \
                    unittest.mock.patch.object(rag_query.query, "__defaults__", (3, None, db_path, 300)):
                out = task_report_refs.lines("missing-security-header", "10038", "CWE-693")
            self.assertIn("Content Security Policy Cheat Sheet", out[-1])
            self.assertEqual("- ASVS: V3.4 Browser Security Mechanism Headers", out[1])


if __name__ == "__main__":
    unittest.main()
