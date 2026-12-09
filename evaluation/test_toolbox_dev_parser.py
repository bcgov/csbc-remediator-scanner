import dataclasses
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.toolbox import dev_parser, gate  # noqa: E402
from tools.toolbox.argv import validate_value  # noqa: E402
from tools.toolbox.catalog import load_catalog  # noqa: E402
from tools.toolbox.errors import ArgvError, GateError  # noqa: E402
from tools.toolbox.scope import parse_approval  # noqa: E402

RAW = json.loads((ROOT / "test" / "toolbox" / "approval-nmap.json").read_text(encoding="utf-8"))
REAL = parse_approval({**RAW, "placeholder": False}) if not RAW.get("placeholder") else parse_approval(RAW)
TOOL = load_catalog().require("schemathesis_openapi")


class DevParserTests(unittest.TestCase):
    def _gate(self, dev, scope):
        with mock.patch.object(gate, "is_dev", return_value=dev), mock.patch.object(gate, "promoted", return_value=set()):
            return gate.check_parser_gate(TOOL, scope)

    def test_dev_accepts_fixture_validated_and_others_refuse(self):
        scope = dataclasses.replace(REAL, placeholder=False)
        self.assertEqual(self._gate(True, scope), "fixture_validated")
        with self.assertRaises(GateError):
            self._gate(False, scope)

    def test_first_live_run_promotes_once_and_only_in_dev(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "live.json"
            with mock.patch.object(dev_parser, "is_dev", return_value=False):
                self.assertFalse(dev_parser.promote("x", "fixture_validated", path))
            with mock.patch.object(dev_parser, "is_dev", return_value=True):
                self.assertTrue(dev_parser.promote("x", "fixture_validated", path))
                self.assertFalse(dev_parser.promote("x", "fixture_validated", path))
            self.assertEqual(dev_parser.promoted(path), {"x"})

    def test_schemathesis_methods_get_only_through_oc_tunnel(self):
        sandbox = dataclasses.replace(REAL, oc_tunnel=None)
        oc = dataclasses.replace(REAL, oc_tunnel="oc-example-service", lab_container=None)
        self.assertEqual(validate_value("http_methods", "[A-Z]+", TOOL, sandbox), "[A-Z]+")
        self.assertEqual(validate_value("http_methods", "GET", TOOL, oc), "GET")
        with self.assertRaises(ArgvError):
            validate_value("http_methods", "[A-Z]+", TOOL, oc)


if __name__ == "__main__":
    unittest.main()
