from datetime import datetime, timezone
import json
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.toolbox.catalog import Tool  # noqa: E402
from tools.toolbox.errors import ScopeError  # noqa: E402
from tools.toolbox.scope import authorize, parse_approval, route_allows  # noqa: E402

RAW = json.loads((ROOT / "test" / "toolbox" / "approval-nmap.json").read_text(encoding="utf-8"))
TOOL = Tool(id="nmap_connect_scan", tier=1, enabled_default=True, loadable=True,
            image_upstream=None, image_digest=None, template=("nmap",), deny_list=(),
            required_approvals=("other_kind",), parser_id=None, parser_status="x", limits={})


def at(hour):
    return lambda: datetime(2026, 11, 19, hour, 0, 0, tzinfo=timezone.utc)


class ScopeTests(unittest.TestCase):
    def test_authorize_refuses_other_run(self):  # scope.py:254-255
        with self.assertRaises(ScopeError):
            authorize(TOOL, parse_approval(RAW), run_id="other", now=at(1))
