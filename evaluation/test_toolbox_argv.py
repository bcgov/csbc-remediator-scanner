import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.toolbox.argv import validate_value  # noqa: E402
from tools.toolbox.catalog import Tool  # noqa: E402
from tools.toolbox.errors import ArgvError  # noqa: E402
from tools.toolbox.scope import parse_approval  # noqa: E402

RAW = json.loads((ROOT / "test" / "toolbox" / "approval-nmap.json").read_text(encoding="utf-8"))
SCOPE = parse_approval(RAW)
TOOL = Tool(id="nmap_connect_scan", tier=1, enabled_default=True, loadable=True,
            image_upstream=None, image_digest=None,
            template=("nmap", "-p", "{port_list}", "--max-rate", "{max_rate}", "{target_host}"),
            deny_list=(), required_approvals=(), parser_id=None, parser_status="x",
            limits={"max_seconds": 120, "max_packets_per_second": 50, "max_ports": 3,
                    "max_output_bytes": 1000})


class ArgvTests(unittest.TestCase):
    def test_host_outside_the_approval_is_refused(self):  # argv.py:94-95
        with self.assertRaises(ArgvError):
            validate_value("target_host", "127.0.0.2", TOOL, SCOPE)
