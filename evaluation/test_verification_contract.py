import copy
from datetime import datetime, timezone
import unittest

from verification.contracts import (
    APPROVAL_SCHEMA,
    REQUEST_SCHEMA,
    ContractError,
    authorize_request,
    validate_approval,
    validate_request,
)


NOW = datetime(2026, 11, 5, 12, 0, tzinfo=timezone.utc)


def records(phase="baseline"):
    subject = {
        "repository": "example/lab-service",
        "issue": 12,
        "finding_id": "VULN-001",
        "revision": "a" * 40,
    }
    implementer = "coding-session-1" if phase == "candidate" else None
    request = {
        "schema": REQUEST_SCHEMA,
        "request_id": "request-1",
        "subject": subject,
        "phase": phase,
        "target_ref": "lab-1",
        "recipe_ref": "synthetic-marker-v1",
        "approval_ref": "approval-1",
        "verifier_ref": "verifier-session-1",
        "implementer_ref": implementer,
    }
    approval = {
        "schema": APPROVAL_SCHEMA,
        "approval_id": "approval-1",
        "status": "approved",
        "owner_ref": "owner-1",
        "approver_ref": "approver-1",
        "expires_at": "2026-11-05T12:01:00Z",
        "scope": {
            "subject": copy.deepcopy(subject),
            "phase": phase,
            "target_ref": "lab-1",
            "recipe_ref": "synthetic-marker-v1",
            "verifier_ref": "verifier-session-1",
            "implementer_ref": implementer,
            "environment": "lab",
            "data_class": "synthetic",
            "identity_ref": "lab-anonymous",
            "methods": ["GET"],
            "routes": ["/control", "/probe"],
            "max_requests": 2,
            "max_seconds": 30,
            "target_sha256": "a" * 64,
            "recipe_sha256": "b" * 64,
        },
    }
    return request, approval


class VerificationContractTests(unittest.TestCase):
    def test_matching_baseline_and_candidate_scopes_are_accepted(self):
        for phase in ("baseline", "candidate"):
            with self.subTest(phase=phase):
                request, approval = records(phase)
                authorize_request(request, approval, now=NOW)

    def test_request_cannot_supply_target_url_command_or_inline_approval(self):
        for key, value in (
            ("target_url", "https://example.invalid"),
            ("command", "run-this"),
            ("approval", {"status": "approved"}),
        ):
            with self.subTest(key=key):
                request, _ = records()
                request[key] = value
                with self.assertRaises(ContractError):
                    validate_request(request)

    def test_every_subject_and_action_reference_must_match(self):
        changes = (
            ("subject", "repository", "other/service"),
            ("subject", "issue", 13),
            ("subject", "finding_id", "VULN-002"),
            ("subject", "revision", "b" * 40),
            (None, "phase", "candidate"),
            (None, "target_ref", "other-lab"),
            (None, "recipe_ref", "other-recipe"),
            (None, "approval_ref", "other-approval"),
            (None, "verifier_ref", "other-verifier"),
        )
        for parent, key, value in changes:
            with self.subTest(key=key):
                request, approval = records()
                (request[parent] if parent else request)[key] = value
                # A candidate also requires an implementer; either way it must not be authorized.
                with self.assertRaises(ContractError):
                    authorize_request(request, approval, now=NOW)

    def test_candidate_requires_a_separate_recorded_implementer(self):
        request, approval = records("candidate")
        request["implementer_ref"] = request["verifier_ref"]
        approval["scope"]["implementer_ref"] = request["verifier_ref"]
        with self.assertRaises(ContractError):
            authorize_request(request, approval, now=NOW)
        request["implementer_ref"] = None
        with self.assertRaises(ContractError):
            validate_request(request)

    def test_expired_pending_and_malformed_approvals_are_rejected(self):
        for change in (
            {"expires_at": "2026-11-05T12:00:00Z"},
            {"expires_at": "2026-11-05T12:01:00"},
            {"status": "pending"},
            {"schema": "csbc.verification.approval/v2"},
        ):
            with self.subTest(change=change):
                request, approval = records()
                approval.update(change)
                with self.assertRaises(ContractError):
                    authorize_request(request, approval, now=NOW)

    def test_approval_does_not_allow_unsafe_scope_shapes(self):
        changes = (
            ("environment", "production"),
            ("data_class", "personal"),
            ("routes", ["https://example.invalid/probe"]),
            ("routes", ["/safe/../private"]),
            ("routes", ["/probe?token=secret"]),
            ("routes", ["/probe", "/probe"]),
            ("methods", ["GET", "SHELL"]),
            ("max_requests", 0),
            ("max_requests", True),
            ("max_seconds", 301),
            ("recipe_sha256", "not-a-digest"),
        )
        for key, value in changes:
            with self.subTest(key=key, value=value):
                _, approval = records()
                approval["scope"][key] = value
                with self.assertRaises(ContractError):
                    validate_approval(approval)

    def test_unversioned_or_incomplete_records_are_rejected(self):
        request, approval = records()
        del request["approval_ref"]
        with self.assertRaises(ContractError):
            validate_request(request)
        del approval["scope"]["routes"]
        with self.assertRaises(ContractError):
            validate_approval(approval)


if __name__ == "__main__":
    unittest.main()
