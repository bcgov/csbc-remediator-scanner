"""Unit tests for the layer proxy wrapper: faults are denies, and only enforce mode raises."""

import os
import unittest
from pathlib import Path
from unittest import mock

from tools import layer_proxy

MISSING = Path("/nonexistent/csbc-layer-proxy")


class LayerProxyTests(unittest.TestCase):
    def test_only_enforce_mode_raises_on_a_deny(self):
        with mock.patch.dict(os.environ, {layer_proxy.ENFORCE_ENV: ""}):
            self.assertEqual(layer_proxy.require("identity", "AGENTS.md", binary=MISSING)["verdict"], "deny")
        with mock.patch.dict(os.environ, {layer_proxy.ENFORCE_ENV: layer_proxy.ENFORCE_ON}):
            with self.assertRaises(PermissionError):
                layer_proxy.require("identity", "AGENTS.md", binary=MISSING)


if __name__ == "__main__":
    unittest.main()
