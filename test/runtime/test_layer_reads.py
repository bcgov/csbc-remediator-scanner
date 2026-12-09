"""Unit tests for the Engine's door reads of Knowledge, Identity and the stage contract."""

import unittest

from runtime import layer_reads


class LayerReadsTests(unittest.TestCase):
    def test_a_bad_stage_name_never_becomes_a_path(self):
        self.assertEqual(layer_reads.files_for("../../etc"), layer_reads.FIXED_FILES)
        self.assertEqual(layer_reads.files_for(None), layer_reads.FIXED_FILES)

    def test_layers_are_read_in_order(self):
        layers = [layer for layer, _ in layer_reads.files_for("00_discover")]
        self.assertEqual(sorted(set(layers), key=layers.index),
                         ["identity", "workflow", "knowledge", "capabilities", "governance"])


if __name__ == "__main__":
    unittest.main()
