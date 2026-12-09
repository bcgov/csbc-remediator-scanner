"""Pre-run checks for Garage 2.0: the lab and the binary must still be what was approved or built."""

import hashlib
import json
import os
import re
import time

from . import garage2_oc
from .capability_base import _lab_container
from .capability_verify_scope import _lab_revision
from .contracts import RuntimeFault


def lab_unchanged(task, scope):
    """Refuse to run when the image is no longer the one a person approved."""
    current = garage2_oc.revision() if scope.get("oc_tunnel") else _lab_revision(_lab_container(task))
    if current != scope["revision"]:
        raise RuntimeFault("The lab changed after approval; the verification was not run.", "verify_unavailable")


def binary_fresh(binary):
    """Refuse a binary older than its sources (crates/garage2-rs/src/*.rs, Cargo.toml)."""
    crate = binary.parents[2]
    sources = [crate / "Cargo.toml", *(crate / "src").glob("*.rs")]
    if any(path.stat().st_mtime > binary.stat().st_mtime for path in sources if path.is_file()):
        raise RuntimeFault("Garage 2.0 binary is out of date; rebuild crates/garage2-rs", "verify_unavailable")


def confidence(status, traffic):
    """confirmed = reproduced and witnessed by proxy traffic; probable = inferred without that witness."""
    if status == "confirmed":
        return "confirmed" if traffic else "probable"
    return "probable" if status == "undetermined" else None


def ascii_head(text, size=200):
    return text.encode("ascii", "replace").decode("ascii")[:size].strip()


def count_records(tmp):
    try:
        with open(os.path.join(tmp, "proxy", "proxy-records.jsonl"), encoding="utf-8") as handle:
            return sum(1 for line in handle if line.strip())
    except OSError:
        return None


def _meta(scope, approval):
    recipe = json.dumps(scope["recipe"], sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    who = re.sub(r"[^A-Za-z0-9_-]", "-", f"{approval['decided_by']}-{int(approval['decided_at'])}")[:80]
    return {"schema": "csbc.verification.result/v1", "run_id": scope["run_id"], "phase": "verification",
            "request_id": scope["run_id"], "recipe_ref": scope["recipe"].get("recipe_ref"), "approval_ref": who,
            "executor": "garage2", "recipe_sha256": hashlib.sha256(recipe.encode("ascii")).hexdigest(),
            "target_sha256": scope["revision"], "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
