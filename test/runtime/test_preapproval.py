"""Unit tests for pre-approval matching: what passes without a click, and what must not."""

import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from runtime.store_preapproval import find_match

NOW = datetime(2026, 11, 20, tzinfo=timezone.utc)
SCOPE = {"run_id": "r1", "tool": "nmap_connect_scan", "target": {"host": "lab.test", "ports": [8080]}}
ENTRY = {"id": "pa-1", "tool": "scan_nmap", "scope": {k: v for k, v in SCOPE.items() if k != "run_id"},
         "approver": "Ana", "issued_at": NOW.isoformat(), "valid_days": 7}


def match(entry, scope=SCOPE, days_later=1, raw=None):
    path = Path(tempfile.mkdtemp()) / "preapprovals.json"
    path.write_text(raw if raw is not None else json.dumps({"preapprovals": [entry]}), encoding="utf-8")
    return find_match("scan_nmap", scope, (NOW + timedelta(days=days_later)).timestamp(), path)


class PreapprovalTests(unittest.TestCase):
    def test_other_scope_broken_or_missing_file_never_match(self):
        self.assertIsNone(match(ENTRY, {**SCOPE, "target": {"host": "other.test", "ports": [8080]}}))
        self.assertIsNone(match(ENTRY, raw="{not json"))
        self.assertIsNone(find_match("scan_nmap", SCOPE, NOW.timestamp(), Path("/nonexistent/x.json")))


if __name__ == "__main__":
    unittest.main()
