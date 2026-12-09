"""Unit tests for the admin web writes, on temporary files only."""

import tempfile
import time
import unittest
from pathlib import Path

from unittest import mock

from runtime import admin_data, admin_write
from runtime import admin_preapprovals as pre
from runtime import capabilities
from runtime.store_preapproval import find_match

GOOD = {"name": "Ana", "confirm": True, "tool": "scan_nmap", "app_id": "synthetic-lab", "valid_days": 7}


class AdminWriteTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.file, self.audit = self.dir / "preapprovals.json", self.dir / "audit.jsonl"

    def test_a_created_preapproval_matches_the_scope_the_gate_will_ask_for(self):
        entry_id = pre.create(GOOD, self.file, self.audit)["id"]
        task = {"id": "real-task", "target": {"lab_container": "csbc-lab-synthetic"}}
        scope = capabilities.approval_scope("scan_nmap", task)
        self.assertEqual(find_match("scan_nmap", scope, time.time(), self.file)["id"], entry_id)
        self.assertIsNone(find_match("scan_zap", scope, time.time(), self.file))
        pre.revoke({"name": "Ana", "confirm": True, "id": entry_id}, self.file, self.audit)
        self.assertIsNone(find_match("scan_nmap", scope, time.time(), self.file))
        self.assertEqual(len(self.audit.read_text().splitlines()), 2)

    def test_image_records_are_listed_and_only_a_person_accepts_them(self):
        rec = "knowledge/decisions/toolbox-image-x.md"
        (self.dir / "knowledge/decisions").mkdir(parents=True)
        (self.dir / rec).write_text("---\nstatus: proposed\naccepted_by:\n---\nbody\n")
        manifest = self.dir / "m.json"
        manifest.write_text('{"layers": {}}')
        data = {"name": "Ana", "confirm": True, "layer": "capabilities", "path": rec}
        with mock.patch.object(admin_data, "ROOT", self.dir):
            self.assertIn(rec, [p for p, _ in admin_data.layer_files("capabilities")])
            admin_write.accept_versions({**data, "name": "dev-standing-accept"}, manifest, self.audit)
            self.assertIn("status: proposed", (self.dir / rec).read_text())
            admin_write.accept_versions(data, manifest, self.audit)
        text = (self.dir / rec).read_text()
        self.assertIn("status: accepted\naccepted_by: Ana\naccepted_at: ", text)
        self.assertTrue(text.endswith("---\nbody\n"))


if __name__ == "__main__":
    unittest.main()
