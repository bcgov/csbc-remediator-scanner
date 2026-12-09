"""Unit test for runtime/zap_access.py: the OpenAPI seed values (no network, portfolio mocked)."""

import unittest
from unittest import mock

from runtime import zap_access

BOOK = {"apps": [{"id": "api", "openapi_path": "/swagger/v1/swagger.json"}, {"id": "plain"}]}
SPEC = "http://api.test:18089/swagger/v1/swagger.json"


def _task(app, route="/"):
    return {"app": app, "approval": {"scope": {"route": route, "target": {"url": "http://api.test:18089/"}}}}


class SeedArgsTests(unittest.TestCase):
    def test_seed_args_by_tool_route_and_app(self):
        with mock.patch.object(zap_access.portfolio, "load", return_value=BOOK):
            self.assertEqual(zap_access.seed_args(_task("api"), "zap_full_active"),
                             ("--set", f"target_url={SPEC}", "--set", f"openapi_url={SPEC}"))
            self.assertEqual(zap_access.seed_args(_task("api"), "zap_baseline"), ("--set", f"target_url={SPEC}"))
            self.assertEqual(zap_access.seed_args(_task("api", "/api/"), "zap_full_active"), ())
            self.assertEqual(zap_access.seed_args(_task("plain"), "zap_full_active"), ())


class LoginRetryTests(unittest.TestCase):
    def test_token_request_retries_three_times_then_blocks(self):
        book = {"apps": [{"id": "a", "auth": {"token_url": "http://127.0.0.1:18090/t", "password_env": "P"}}]}
        with mock.patch.object(zap_access.portfolio, "load", return_value=book), \
                mock.patch.dict("os.environ", {"P": "x"}), mock.patch.object(zap_access.time, "sleep") as nap, \
                mock.patch.object(zap_access.Path, "touch"), \
                mock.patch.object(zap_access.urllib.request, "urlopen", side_effect=OSError) as call:
            with self.assertRaises(zap_access.RuntimeFault):
                zap_access.header_value("a")
        self.assertEqual((call.call_count, nap.call_count), (4, 3))


if __name__ == "__main__":
    unittest.main()
