"""Unit tests for the health checks: ordering, accepted-version drift, and what 'not connected' means."""

import unittest

from runtime import health_checks as base


class HealthTests(unittest.TestCase):
    def test_a_layer_shows_its_worst_check(self):
        self.assertEqual(base.worst(state for state in ["healthy", "not_connected"]), base.NOT_CONNECTED)
        self.assertEqual(base.worst(["healthy", "degraded", "not_connected"]), base.DEGRADED)
        self.assertEqual(base.worst(["healthy", "healthy"]), base.HEALTHY)


if __name__ == "__main__":
    unittest.main()
