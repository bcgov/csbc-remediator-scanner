"""Unit tests for the per-app verification subject read from the portfolio."""

import json
import tempfile
import unittest
from pathlib import Path

from runtime import portfolio_subject

APP = {"id": "a", "name": "A", "source": "local_docker", "scannable": True, "lab_container": "c",
       "mode": "lab", "data_class": "synthetic"}
SOURCES = [{"id": "local_docker", "label": "L", "enabled": True}]


def _subject_for(app, app_id="a"):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "portfolio.json"
        path.write_text(json.dumps({"sources": SOURCES, "apps": [app]}), encoding="utf-8")
        return portfolio_subject.subject_for(app_id, path)


class PortfolioSubjectTests(unittest.TestCase):
    def test_an_unknown_app_is_none(self):
        self.assertIsNone(_subject_for({**APP, "subject": {"repository": "o/n", "issue": 1}}, "other"))


if __name__ == "__main__":
    unittest.main()
