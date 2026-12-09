"""Pre-approvals: a named person approves an exact tool and scope ahead of time, in
governance/preapprovals.json. A scan whose tool and scope match an active entry runs without a new
click; anything else still waits for a person. It fails closed: a missing or broken file, a bad
entry, or an expired or revoked one never matches.

Entry shape: {"id", "tool", "scope", "approver", "issued_at" (ISO with offset), "valid_days" (7 or 14),
"revoked" (optional)}. The scope is stored without the per-task keys in VOLATILE_SCOPE_KEYS."""

import json
import re
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit

PREAPPROVALS_FILE = Path(__file__).resolve().parents[1] / "governance" / "preapprovals.json"
ALLOWED_VALID_DAYS = (7, 14)
# Per-task or agent-chosen keys that are NOT pinned by a pre-approval: run_id is new every task;
# route and mode are the agent's own choices on a dispatch, and the one Authorize-all (custom)
# click is what authorizes them, so a single pre-approval covers whatever path/mode the agent picks.
VOLATILE_SCOPE_KEYS = ("run_id", "route", "mode")
VERIFY_TOOL = "verify_candidate"  # same id as capability_base.VERIFY_TOOL
APPROVER_NAME = re.compile(r"[A-Za-z0-9@_. -]{1,64}")  # same shape as the approver label
REQUIRED_KEYS = {"id", "tool", "scope", "approver", "issued_at", "valid_days"}


def _origin(target):
    """A scan target with any agent-chosen path stripped back to scheme://host:port/, so one
    pre-approval covers whatever path the agent scans. Non-URL targets (nmap) pass through."""
    if isinstance(target, dict) and isinstance(target.get("url"), str):
        u = urlsplit(target["url"])
        return {**target, "url": f"{u.scheme}://{u.netloc}/"}
    return target


def stable_scope(scope):
    """What a pre-approval pins: the whole scope except the per-task keys, with the target URL
    normalized to its origin so the agent's chosen scan path does not change what is pre-approved."""
    stable = {key: value for key, value in scope.items() if key not in VOLATILE_SCOPE_KEYS}
    if "target" in stable:
        stable["target"] = _origin(stable["target"])
    return stable


ACTIVE, EXPIRED, REVOKED, INVALID = "active", "expired", "revoked", "invalid"


def expires_at(entry):
    """The end of the validity window (a timezone-aware datetime), or None for a malformed entry."""
    try:
        issued = datetime.fromisoformat(entry["issued_at"])
        return issued + timedelta(days=entry["valid_days"]) if issued.tzinfo is not None else None
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


def entry_status(entry, now):
    """active, expired, revoked or invalid (bad shape, name, validity or dates) at time `now`."""
    try:
        if (not REQUIRED_KEYS <= set(entry) or entry["valid_days"] not in ALLOWED_VALID_DAYS
                or not APPROVER_NAME.fullmatch(entry["approver"])):
            return INVALID
        end = expires_at(entry)
        if end is None or now < datetime.fromisoformat(entry["issued_at"]).timestamp():
            return INVALID
        if entry.get("revoked") is True:
            return REVOKED
        return ACTIVE if now < end.timestamp() else EXPIRED
    except (TypeError, ValueError, AttributeError):
        return INVALID


def _active(entry, now):
    return entry_status(entry, now) == ACTIVE


def find_match(tool, scope, now, path=PREAPPROVALS_FILE):
    """The active entry that approves exactly this tool and scope at time `now`, or None."""
    try:
        entries = json.loads(Path(path).read_text(encoding="utf-8"))["preapprovals"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    wanted = stable_scope(scope)
    for entry in entries if isinstance(entries, list) else ():
        if (isinstance(entry, dict) and _active(entry, now) and entry["tool"] == tool
                and tool != VERIFY_TOOL and isinstance(entry["scope"], dict) and stable_scope(entry["scope"]) == wanted):
            return entry
    return None
