"""Create local-only synthetic records for the disposable Docker demo."""

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re

from verification.contracts import APPROVAL_SCHEMA, REQUEST_SCHEMA, record_digest
from verification.executor import RECIPE_SCHEMA, TARGET_SCHEMA


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("baseline", "candidate"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--revision", help="Synthetic lab commit ID, if the demo uses a Git fixture")
    args = parser.parse_args()
    args.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    revision = args.revision or ("a" if args.phase == "baseline" else "b") * 40
    if not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", revision):
        parser.error("--revision must be a full lowercase commit ID")
    subject = {"repository": "example/synthetic-lab", "issue": 1, "finding_id": "VULN-001", "revision": revision}
    implementer = None if args.phase == "baseline" else "lab-coding-session"
    request = {
        "schema": REQUEST_SCHEMA, "request_id": f"lab-{args.phase}", "subject": subject,
        "phase": args.phase, "target_ref": f"lab-{args.phase}", "recipe_ref": "lab-recipe-v1",
        "approval_ref": f"lab-approval-{args.phase}", "verifier_ref": "lab-verifier-session",
        "implementer_ref": implementer,
    }
    target = {
        "schema": TARGET_SCHEMA, "target_ref": request["target_ref"], "environment": "lab",
        "data_class": "synthetic", "revision": revision, "origin": "http://lab:8080",
    }
    recipe = {
        "schema": RECIPE_SCHEMA, "recipe_ref": request["recipe_ref"], "identity_ref": "lab-anonymous",
        "control": {"method": "GET", "path": "/control", "expected": {"status": 200, "body_contains": "lab-service-ready"}},
        "probe": {
            "method": "GET", "path": "/probe",
            "vulnerable": {"status": 200, "body_contains": "lab-vulnerable"},
            "not_vulnerable": {"status": 200, "body_contains": "lab-fixed"},
        },
    }
    approval = {
        "schema": APPROVAL_SCHEMA, "approval_id": request["approval_ref"], "status": "approved",
        "owner_ref": "synthetic-owner", "approver_ref": "synthetic-approver",
        "expires_at": (datetime.now(timezone.utc) + timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "scope": {
            "subject": subject, "phase": args.phase, "target_ref": request["target_ref"],
            "recipe_ref": request["recipe_ref"], "verifier_ref": request["verifier_ref"],
            "implementer_ref": implementer, "environment": "lab", "data_class": "synthetic",
            "identity_ref": "lab-anonymous", "methods": ["GET"], "routes": ["/control", "/probe"],
            "max_requests": 2, "max_seconds": 15,
            "target_sha256": record_digest(target), "recipe_sha256": record_digest(recipe),
        },
    }
    for name, value in (("request", request), ("approval", approval), ("target", target), ("recipe", recipe)):
        path = args.directory / f"{name}.json"
        with path.open("x", encoding="utf-8") as handle:
            json.dump(value, handle, indent=2, sort_keys=True)
            handle.write("\n")
        path.chmod(0o600)


if __name__ == "__main__":
    main()
