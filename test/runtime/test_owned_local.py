"""Unit tests for the owned_local flavour of internal_lab: data classes and container labels."""

import json
import unittest
from types import SimpleNamespace as NS

from tools.toolbox import egress
from tools.toolbox.errors import RunnerError

LAB = "example-api-live"


def inspect(document):
    return NS(returncode=0, stdout=json.dumps([document]).encode())


class OwnedLocalTests(unittest.TestCase):
    def test_no_expected_labels_is_refused_never_skipped(self):
        for labels in ((), None):
            with self.assertRaises(RunnerError):
                egress.check_lab_network(inspect({}), inspect({}), network_name="net", lab_container=LAB,
                                         tool_container="tool", tool_attached=False, labels=labels)


if __name__ == "__main__":
    unittest.main()
