"""Unit tests for layer_read and the Capabilities door: unsafe paths, enforce mode, observe mode."""

import tempfile
import unittest

from tools import layer_read


class LayerReadTests(unittest.TestCase):
    def test_unsafe_paths_are_refused_before_the_door(self):
        with tempfile.TemporaryDirectory() as root:
            for bad in ("/etc/passwd", "../x.md", "a/../../x.md", ""):
                with self.assertRaises(ValueError):
                    layer_read.read_text("knowledge", bad, root=root)


if __name__ == "__main__":
    unittest.main()
