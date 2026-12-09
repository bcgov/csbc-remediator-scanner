from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.toolbox.catalog import Catalog, Tool  # noqa: E402
from tools.toolbox.denylist import first_denied, matches_deny  # noqa: E402
from tools.toolbox.errors import CatalogError  # noqa: E402


def tool(**changes):
    fields = dict(id="t", tier=1, enabled_default=True, loadable=True, image_upstream=None,
                  image_digest=None, template=("t",), deny_list=(), required_approvals=(),
                  limits={}, parser_id=None, parser_status="x")
    fields.update(changes)
    return Tool(**fields)


class CatalogTests(unittest.TestCase):
    def test_require_refuses_tier_disabled_and_unloadable(self):  # catalog.py:103-109
        for changes in ({"tier": 2}, {"loadable": False}, {"enabled_default": False}):
            with self.assertRaises(CatalogError, msg=str(changes)):
                Catalog(tools={"t": tool(**changes)}).require("t")
        self.assertEqual(Catalog(tools={"t": tool()}).require("t").id, "t")

class DenylistTests(unittest.TestCase):
    def test_exact_equals_and_glob_forms_match(self):  # denylist.py:35-49
        self.assertEqual(matches_deny("--script=x", ["--script"]), "--script")
        self.assertEqual(first_denied(["nmap", "-D1.2.3.4"], ["-D"]), (1, "-D"))
        self.assertIsNone(matches_deny("-p", ["--script"]))
