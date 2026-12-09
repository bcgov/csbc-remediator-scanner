"""Closed runtime vocabulary and boundary validation (the checks live in contract_*.py)."""

import re

from tools.run_record import redact

from .contract_checks import ID, RuntimeFault, identifier, integer, object_only, text
from .contract_decision import SEVERITIES, VULNCLASS, Decision
from .contract_json import STRICT, _invalid_constant, _unique_object, decode_json, encode_json

APP = re.compile(r"[a-z][a-z0-9-]{0,47}\Z")
FIXTURES = ("access-control-gap", "access-control-fixed", "insufficient-evidence")
PLANNERS = ("demo", "copilot", "local", "claude")  # claude: DEV only (claude_planner.py)
NODE_KINDS = ("begin", "goal", "intent", "fact", "finding", "hint", "digest")
RELATIONS = ("spawns", "derived_from", "yields", "proves", "covers")
SCHEMA_VERSION = 2
APPROVAL_STATUSES = ("pending", "approved", "denied", "consumed")
AWAITING_APPROVAL = "awaiting_approval"  # task status: an intent waits for a human decision
APPROVAL_TTL_SECONDS = 600  # A decision older than this at consume time is refused.
INTENT_MAX_SECONDS = 1860  # Hard cap per intent: longest approved scan (zap_full_active, 1800 s) + margin; a shorter cap would expire the lease mid-scan.
LEASE_SECONDS = INTENT_MAX_SECONDS + 60  # Never shorter than the longest tool run: a stalled heartbeat (two tasks, suspend) must not kill a live scan.
HEARTBEAT_SECONDS = 10
BUDGET_PENDING = "budget: pending (to be set once patterns are known)"
TIME_LIMIT_PENDING = BUDGET_PENDING  # kept for callers that name the time limit specifically
# Sentinel 0 means "no cap, pending to limit" for the three budgets (their columns are NOT NULL).
# We observe the recorded used_rounds/used_steps/elapsed first, then set a real number later.
NO_TIME_LIMIT = 0  # max_seconds sentinel: no per-task time cap, deadline stays NULL.
NO_ROUND_LIMIT = 0  # max_rounds sentinel: no planner round cap.
NO_STEP_LIMIT = 0  # max_steps sentinel: no capability attempt cap.


def task_deadline(now, max_seconds):
    """Deadline for a task, or None (open) when no time limit is set."""
    return now + max_seconds if max_seconds else None


def deadline_passed(task, now):
    """True only when a deadline exists and has passed; an absent deadline never expires."""
    return task["deadline"] is not None and now >= task["deadline"]


def budget_available(used, cap):
    """True while the budget allows one more; a cap of 0 means unlimited (pending to limit)."""
    return cap == 0 or used < cap


COVERAGE_LIMIT = 50  # Most asset rows in one bounded coverage response.
TERMINAL = frozenset({"completed", "cancelled", "blocked", "failed", "interrupted"})
# The execution kernel (tools/engine.py) records only its registered capabilities.
CAPABILITY = "agentic.py"
LIMITS = (
    "Synthetic fixtures only. No target requests or live Garage adapter.",
    "Runtime observations are not reviewed Knowledge or accepted stage outputs.",
    "Task completion is not authorization, owner acceptance, or a stage handoff.",
)


def safe_error(error):
    if isinstance(error, RuntimeFault):
        return redact(str(error), 240)
    return "A runtime operation failed. See the local log; no success is claimed."
