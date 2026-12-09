"""Garage 2.0 scope: the exact envelope a person approves for a hypothesis-driven verification.

Switch: CSBC_GARAGE=2. The Rust binary (crates/garage2-rs) validates the agent's recipe against the
routes the scan saw, so a recipe can never name a path nobody observed. The scope carries "garage": 2,
so an approval made now still runs on Garage 2.0 even if the switch is turned off afterwards."""

import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

from .capability_base import LAB_HOST, LAB_PORT, VERIFY_TOOL, _lab_container, _minimal_env
from .capability_verify_scope import _lab_revision, _verify_subject
from .contracts import RuntimeFault
from . import garage2_oc
from .garage2_checks import ascii_head, binary_fresh
from .method_catalog import SAFE, http_methods, safe_methods

BINARY = Path(__file__).resolve().parents[1] / "crates" / "garage2-rs" / "target" / "release" / "garage2"
LIMITS = {"max_requests": 40, "max_seconds": 60}
ERROR_PAGE = re.compile(r"/g2-nf-[0-9a-f]{8}")  # the one path the agent may make up: a page that must not exist


def enabled():
    return os.environ.get("CSBC_GARAGE") == "2"


def literal_paths(recipe):
    """Every literal path the recipe uses (control candidates and refutation paths, not @control)."""
    try:
        paths = list(recipe["control"]["candidates"]) + [item["path"] for item in recipe["refutations"]]
    except (KeyError, TypeError):
        return []
    return sorted({path for path in paths if isinstance(path, str) and path != "@control"})


def methods_for(payload):
    """The methods this run may use: the safe ones by default, plus any catalog methods the proposal names.
    Naming them only puts them in the scope a person approves; nothing runs without that approval."""
    asked = payload.get("methods") if isinstance(payload, dict) else None
    if asked is None:
        return safe_methods()
    known = http_methods()
    if not isinstance(asked, list) or not asked or not all(isinstance(m, str) and m.upper() in known for m in asked):
        raise RuntimeFault("The proposed verification methods were refused.", "invalid_agent_decision")
    return [m for m in known if m in {x.upper() for x in asked}]


def validate(recipe, routes, methods):
    """The normalized recipe from the Rust validator, or a RuntimeFault. Fails closed."""
    refused = RuntimeFault("The proposed verification recipe was refused by the Garage 2.0 validator.",
                           "invalid_agent_decision")
    if not BINARY.is_file():
        raise RuntimeFault("Garage 2.0 is not built (crates/garage2-rs).", "verify_unavailable")
    binary_fresh(BINARY)
    argv = [str(BINARY), "validate", "--routes", ",".join(routes), "--methods", ",".join(methods),
            "--max-requests", str(LIMITS["max_requests"])]
    try:
        done = subprocess.run(argv, input=json.dumps(recipe), capture_output=True, text=True, timeout=10,
                              shell=False, env=_minimal_env())
        if done.returncode != 0:
            detail = ascii_head(done.stderr)
            raise RuntimeFault("The proposed verification recipe was refused by the Garage 2.0 validator"
                               + (f": {detail}" if detail else "."), "invalid_agent_decision")
        return json.loads(done.stdout)["recipe"]
    except RuntimeFault:
        raise
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError) as exc:
        raise RuntimeFault(f"{refused}: validator run failed ({type(exc).__name__})",
                           "invalid_agent_decision") from None


def build(task, payload):
    """The approval scope: the exact recipe, tags and routes a person approves."""
    recipe = payload.get("recipe") if isinstance(payload, dict) else None
    tags = payload.get("tags") if isinstance(payload, dict) else None
    oc, subject, seen = garage2_oc.app_for(task), _verify_subject(task), task.get("seen_routes") or ()
    lab = None if oc else _lab_container(task)
    methods = methods_for(payload)
    scope = {"schema_version": 1, "tool": VERIFY_TOOL, "target": {"url": f"http://{LAB_HOST}:{LAB_PORT}"},
             "method": ", ".join(methods), "methods": methods, "data_class": "synthetic", "identity_ref": "lab-anonymous",
             "limits": dict(LIMITS), "network_class": "private", "garage": 2,
             "subject": {"repository": subject["repository"], "issue": subject["issue"]}}
    scope.update(garage2_oc.scope_fields(oc, methods) if oc else {"lab_container": lab, "revision": _lab_revision(lab)})
    if not set(methods) <= SAFE:
        scope["effect"] = "This check may change data in the app."  # part of the pinned scope
    if not isinstance(recipe, dict) or not isinstance(tags, dict):
        raise RuntimeFault("The proposed verification recipe was refused by the Garage 2.0 validator.",
                           "invalid_agent_decision")
    used = literal_paths(recipe)
    allowed = sorted(path for path in used if path in seen or ERROR_PAGE.fullmatch(path))
    if any("," in path for path in allowed):
        raise RuntimeFault("A route contains a comma; the verification was refused.", "invalid_agent_decision")
    clean = validate(recipe, allowed, methods)
    canonical = json.dumps(clean, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    digest = hashlib.sha256(canonical.encode("ascii")).hexdigest()[:8]
    return dict(scope, run_id=f"csbc-{VERIFY_TOOL}-{task['id']}-{digest}", recipe=clean, tags=tags,
                route=", ".join(allowed))
