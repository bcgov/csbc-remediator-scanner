import copy
from datetime import datetime, timedelta, timezone
import unittest
from unittest.mock import patch, Mock

from test_verification_contract import records
from verification.browser import BROWSER_SCHEMA, execute_browser, validate_recipe, _fetch_without_redirects
from verification.contracts import ContractError, record_digest, _routes
from verification.executor import TARGET_SCHEMA


class BrowserContractTests(unittest.TestCase):
    def setUp(self):
        self.request, self.approval = records()
        self.approval["expires_at"] = (datetime.now(timezone.utc) + timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.target = {"schema": TARGET_SCHEMA, "target_ref": "lab-1", "environment": "lab", "data_class": "synthetic", "revision": "a" * 40, "origin": "http://localhost:8080"}
        self.recipe = {"schema": BROWSER_SCHEMA, "recipe_ref": "synthetic-marker-v1", "identity_ref": "lab-anonymous",
                       "control": {"path": "/control", "check": {"selector": "#health", "property": "text", "contains": "ready"}},
                       "actions": [{"type": "goto", "path": "/probe"}, {"type": "fill", "selector": "#input", "value": "synthetic"}, {"type": "click", "selector": "#submit"}],
                       "probe": {"selector": "#result", "property": "text", "vulnerable": "unsafe", "not_vulnerable": "safe"}}
        self.bind()

    def bind(self):
        self.approval["scope"]["target_sha256"] = record_digest(self.target)
        self.approval["scope"]["recipe_sha256"] = record_digest(self.recipe)

    def test_redirect_response_is_never_fulfilled(self):
        route = Mock()
        route.fetch.return_value.status = 302
        with self.assertRaises(ContractError):
            _fetch_without_redirects(route)
        route.fetch.assert_called_once_with(max_redirects=0)
        route.fulfill.assert_not_called()

    def test_approved_declarative_recipe(self):
        self.assertEqual(validate_recipe(self.recipe, self.request, self.approval), self.recipe)

    def test_exact_synthetic_query_and_secret_query_rejection(self):
        self.assertEqual(_routes(["/cities/search?searchVal=Vancouver&limit=15"]), ["/cities/search?searchVal=Vancouver&limit=15"])
        for route in ("/cities?token=secret", "/cities?api_key=x", "/cities?searchVal=%2F"):
            with self.subTest(route=route), self.assertRaises(ContractError):
                _routes([route])

    def test_commands_script_and_outside_routes_rejected(self):
        for action in ({"type": "evaluate", "script": "alert(1)"}, {"type": "goto", "path": "/outside"},
                       {"type": "click", "selector": "#ok", "command": "anything"}, {"type": "goto", "path": "//elsewhere"}):
            with self.subTest(action=action):
                self.recipe["actions"] = [action]
                with self.assertRaises(ContractError):
                    validate_recipe(self.recipe, self.request, self.approval)

    def test_digest_and_approval_fail_before_browser(self):
        for field in ("recipe", "target", "approval"):
            with self.subTest(field=field):
                self.setUp()
                if field == "recipe": self.recipe["actions"][1]["value"] = "changed"
                elif field == "target": self.target["origin"] = "http://localhost:8000"
                else: self.approval["status"] = "pending"
                with patch("verification.browser._preflight") as preflight:
                    with self.assertRaises(ContractError): execute_browser(self.request, self.approval, self.target, self.recipe)
                    preflight.assert_not_called()


if __name__ == "__main__": unittest.main()
