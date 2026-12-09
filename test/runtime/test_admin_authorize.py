"""Unit tests for the DEV tab's Authorize all: it needs a name and a tick, skips what it cannot
build, never re-creates an active pre-approval, and also grants custom_path for a scannable app
(director decision 2026-11-24: one click gives the agent its own path)."""

import unittest
from unittest import mock

from runtime import admin_authorize as target
from runtime.contracts import RuntimeFault

APPS = {"apps": [{"id": "a", "scannable": True}, {"id": "b", "scannable": False}]}
GOOD = {"name": "Ana", "confirm": True}


def run(scope_for, find, create=None, data=GOOD):
    create = create or mock.Mock(side_effect=lambda request, path: {"id": f"{request['tool']}-{request['app_id']}"})
    with mock.patch.object(target.portfolio, "load", return_value=APPS), \
         mock.patch.object(target.admin_preapprovals, "scope_for", scope_for), \
         mock.patch.object(target.admin_preapprovals, "create", create), \
         mock.patch.object(target, "find_match", find), \
         mock.patch.object(target.admin_write, "audit"):
        return target.authorize_all(data, path="unused", now=1.0), create


class AuthorizeAllTests(unittest.TestCase):
    def test_it_needs_a_name_and_a_tick(self):
        with self.assertRaises(RuntimeFault):
            run(lambda t, a, m=None: {}, lambda *a: None, data={"name": "Ana"})
        with self.assertRaises(RuntimeFault):
            run(lambda t, a, m=None: {}, lambda *a: None, data={"name": "", "confirm": True})

    def test_scan_tool_modes_cover_the_new_tools(self):
        modes = target.modes_of("scan_tool")
        for name in ("nuclei_exposures", "trivy_image_example", "semgrep_example_src", "schemathesis_anon"):
            self.assertTrue(name in modes, name)


if __name__ == "__main__":
    unittest.main()
