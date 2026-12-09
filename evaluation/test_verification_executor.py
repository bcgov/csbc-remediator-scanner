import copy
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
import time
import unittest
from unittest.mock import patch

from test_verification_contract import records
from verification.contracts import ContractError, record_digest
from verification.executor import RECIPE_SCHEMA, TARGET_SCHEMA, execute


class LabHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.server.paths.append(self.path)
        if self.path == "/control":
            status, body = 200, self.server.control
        elif self.path == "/probe":
            status, body = self.server.probe_status, self.server.probe
        else:
            status, body = 404, b"missing"
        self.send_response(status)
        if status == 302:
            self.send_header("Location", "/redirected")
        if self.server.truncate and self.path == "/probe":
            self.send_header("Content-Length", str(len(body) + 20))
        self.end_headers()
        try:
            if self.server.slow and self.path == "/probe":
                for byte in body:
                    self.wfile.write(bytes([byte]))
                    self.wfile.flush()
                    time.sleep(0.15)
            else:
                self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def log_message(self, *_args):
        pass


class VerificationExecutorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), LabHandler)
        cls.server.daemon_threads = True
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def setUp(self):
        self.server.paths = []
        self.server.control = b"healthy SECRET-DO-NOT-RECORD"
        self.server.probe = b"vulnerable SECRET-DO-NOT-RECORD"
        self.server.probe_status = 200
        self.server.slow = False
        self.server.truncate = False
        self.request, self.approval = records()
        self.approval["expires_at"] = (datetime.now(timezone.utc) + timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.target = {
            "schema": TARGET_SCHEMA,
            "target_ref": "lab-1",
            "environment": "lab",
            "data_class": "synthetic",
            "revision": "a" * 40,
            "origin": f"http://127.0.0.1:{self.server.server_port}",
        }
        self.recipe = {
            "schema": RECIPE_SCHEMA,
            "recipe_ref": "synthetic-marker-v1",
            "identity_ref": "lab-anonymous",
            "control": {"method": "GET", "path": "/control", "expected": {"status": 200, "body_contains": "healthy"}},
            "probe": {
                "method": "GET", "path": "/probe",
                "vulnerable": {"status": 200, "body_contains": "vulnerable"},
                "not_vulnerable": {"status": 200, "body_contains": "fixed"},
            },
        }
        self.bind_records()

    def bind_records(self):
        self.approval["scope"]["target_sha256"] = record_digest(self.target)
        self.approval["scope"]["recipe_sha256"] = record_digest(self.recipe)

    def run_verifier(self):
        # The host used for unit tests has Docker/sudo privileges. The container
        # integration test must exercise the real reconnaissance separately.
        with patch("verification.executor._preflight"):
            return execute(self.request, self.approval, self.target, self.recipe)

    def test_baseline_records_control_and_probe_without_recording_traffic(self):
        result = self.run_verifier()
        self.assertEqual(result["status"], "confirmed")
        self.assertEqual(self.server.paths, ["/control", "/probe"])
        self.assertEqual([check["outcome"] for check in result["checks"]], ["passed", "observed"])
        encoded = json.dumps(result)
        for sensitive in ("SECRET-DO-NOT-RECORD", self.target["origin"], "vulnerable", "/probe"):
            self.assertNotIn(sensitive, encoded)
        self.assertNotEqual(result["run_id"], self.run_verifier()["run_id"])

    def test_candidate_that_no_longer_reproduces_is_not_automatically_closed(self):
        self.request, self.approval = records("candidate")
        self.approval["expires_at"] = (datetime.now(timezone.utc) + timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.bind_records()
        self.server.probe = b"fixed"
        result = self.run_verifier()
        self.assertEqual(result["status"], "not_reproduced")
        self.assertNotIn("closed", json.dumps(result))

    def test_exact_candidate_body_does_not_accept_extra_disclosed_content(self):
        self.recipe["probe"]["not_vulnerable"] = {"status": 200, "body_equals": "fixed"}
        self.bind_records()
        self.server.probe = b"fixed"
        self.assertEqual(self.run_verifier()["status"], "not_reproduced")
        self.server.probe = b"fixed additional dependency information"
        self.assertEqual(self.run_verifier()["status"], "inconclusive")

    def test_truncated_response_cannot_confirm_or_clear_finding(self):
        self.server.truncate = True
        for body in (b"vulnerable", b"fixed"):
            self.server.probe = body
            self.assertEqual(self.run_verifier()["status"], "inconclusive")

    def test_bad_control_does_not_run_probe(self):
        self.server.control = b"unhealthy"
        # Use a string that does not contain the healthy marker.
        self.server.control = b"broken"
        result = self.run_verifier()
        self.assertEqual(result["status"], "inconclusive")
        self.assertEqual(self.server.paths, ["/control"])

    def test_ambiguous_and_redirected_probe_are_inconclusive(self):
        for status, body in ((200, b"vulnerable and fixed"), (302, b"")):
            with self.subTest(status=status):
                self.server.paths = []
                self.server.probe_status, self.server.probe = status, body
                result = self.run_verifier()
                self.assertEqual(result["status"], "inconclusive")
                self.assertEqual(self.server.paths, ["/control", "/probe"])

    def test_oversize_response_and_hard_deadline_are_inconclusive(self):
        self.server.probe = b"vulnerable" + b"x" * 70_000
        self.assertEqual(self.run_verifier()["status"], "inconclusive")
        self.server.probe = b"vulnerable" + b"x" * 40
        self.server.slow = True
        self.approval["scope"]["max_seconds"] = 1
        started = time.monotonic()
        self.assertEqual(self.run_verifier()["status"], "inconclusive")
        self.assertLess(time.monotonic() - started, 2.5)

    def test_modified_target_or_recipe_and_unauthorized_route_never_make_requests(self):
        for which in ("target", "recipe", "route", "revision", "approval"):
            with self.subTest(which=which):
                self.setUp()
                if which == "target":
                    self.target["origin"] = "http://example.invalid"
                elif which == "recipe":
                    self.recipe["probe"]["vulnerable"]["body_contains"] = "other"
                elif which == "route":
                    self.recipe["probe"]["path"] = "/outside"
                    self.bind_records()  # content is approved, but route is not
                elif which == "revision":
                    self.target["revision"] = "b" * 40
                    self.bind_records()
                else:
                    self.approval["status"] = "pending"
                with self.assertRaises(ContractError):
                    self.run_verifier()
                self.assertEqual(self.server.paths, [])


if __name__ == "__main__":
    unittest.main()
