"""Human decisions on approvals and their single use."""

import hashlib

from .dev_lab_auto import RESERVED
from .contracts import (
    APPROVAL_STATUSES,
    APPROVAL_TTL_SECONDS,
    AWAITING_APPROVAL,
    RuntimeFault,
    decode_json,
    task_deadline,
)


AUTO_EVENT = "approval_dev_auto"


class ApprovalDecisionsMixin:
    def decide_approval(self, approval_id, decision, approver, auto=False, detail=None):
        """Atomic, idempotent human decision. Repeating the same decision returns the row;
        a contradictory one, or one for a task no longer awaiting approval, is a 'conflict'."""
        if decision not in ("approve", "deny"):
            raise RuntimeFault("Decision must be approve or deny.", "invalid_request")
        if (not isinstance(approver, str) or not 1 <= len(approver.strip()) <= 80
                or any(ord(char) < 32 or ord(char) == 127 for char in approver)):
            raise RuntimeFault("Approver must be 1-80 plain characters.", "invalid_request")
        approver, wanted = approver.strip(), ("approved" if decision == "approve" else "denied")
        if approver.lower() in RESERVED and not auto:  # reserved: only the DEV auto switches may use them
            raise RuntimeFault("That approver name is reserved.", "invalid_request")
        with self.transaction():
            row = self.db.execute("SELECT * FROM approvals WHERE id=?", (approval_id,)).fetchone()
            if row is None:
                raise RuntimeFault("Approval was not found.", "not_found")
            if row["status"] == wanted:
                return self._approval(row)
            task = self._task(row["task_id"])
            if row["status"] != "pending" or task["status"] != AWAITING_APPROVAL:
                raise RuntimeFault("This approval can no longer be decided.", "conflict")
            now = self.clock()
            if self.db.execute(
                    "UPDATE approvals SET status=?,decided_by=?,decided_at=? WHERE id=? AND status='pending'",
                    (wanted, approver, now, approval_id)).rowcount != 1:
                raise RuntimeFault("This approval can no longer be decided.", "conflict")
            if decision == "approve":
                # The time a person takes to decide must not eat the task's own wall-clock budget.
                self.db.execute("UPDATE tasks SET status='queued',deadline=?,updated_at=? WHERE id=? AND status=?",
                                (task_deadline(now, task["max_seconds"]), now, row["task_id"], AWAITING_APPROVAL))
                if auto:
                    self._event(row["task_id"], AUTO_EVENT, str(approval_id))
                self._event(row["task_id"], "approval_granted",
                            f"{row['tool']} approved AUTOMATICALLY by DEV auto-approval ({approver}), "
                            f"not by the owner{f' ({detail})' if detail else ''}." if auto else
                            f"{row['tool']} approved by the operator-entered name {approver!r}.")
            else:
                self._finish(row["task_id"], "blocked", f"The owner denied approval for {row['tool']}.")
            return self._approval(self.db.execute("SELECT * FROM approvals WHERE id=?",
                                                  (approval_id,)).fetchone())

    def approvals(self, status=None):
        if status is not None and status not in APPROVAL_STATUSES:
            raise RuntimeFault("Unknown approval status.", "invalid_request")
        with self.lock:
            rows = self.db.execute(
                "SELECT id,task_id,intent_id,tool,scope,scope_sha256,status,decided_by,decided_at,"
                "created_at FROM approvals WHERE (? IS NULL OR status=?) ORDER BY created_at,id",
                (status, status)).fetchall()
            return [self._approval(row) for row in rows]

    def _dev_auto_decided(self, row):
        """Provenance, not a name: only decide_approval(auto=True) writes this event for the approval id."""
        return row["decided_by"] in RESERVED and self.db.execute(
            "SELECT 1 FROM events WHERE task_id=? AND kind=? AND message=?",
            (row["task_id"], AUTO_EVENT, str(row["id"]))).fetchone() is not None

    def consume_approval(self, task_id, intent_id):
        """Single use: verify approved, untampered and fresh, then mark consumed, all in one
        transaction. Returns what capabilities needs to build the toolbox approval. The stored hash
        sits beside the scope in the same row, so it catches corruption, not someone who can write
        the database file."""
        with self.transaction():
            row = self.db.execute("SELECT * FROM approvals WHERE task_id=? AND intent_id=?",
                                  (task_id, intent_id)).fetchone()
            if row is None or row["status"] != "approved":
                raise RuntimeFault("A human approval is required before this scan.", "approval_required")
            if hashlib.sha256(row["scope"].encode("utf-8")).hexdigest() != row["scope_sha256"]:
                raise RuntimeFault("The approved scope no longer matches its recorded hash.",
                                   "approval_tampered")
            # A DEV auto-approval may wait queued behind another scan; only human decisions expire.
            if (not self._dev_auto_decided(row)
                    and self.clock() - row["decided_at"] > APPROVAL_TTL_SECONDS):
                raise RuntimeFault("The approval is too old; request a new task.", "approval_expired")
            if self.db.execute("UPDATE approvals SET status='consumed' WHERE id=? AND status='approved'",
                               (row["id"],)).rowcount != 1:
                raise RuntimeFault("This approval was already used.", "approval_consumed")
            self._event(task_id, "approval_consumed", f"Approval for {row['tool']} was used once.")
            return {"scope": decode_json(row["scope"]), "decided_by": row["decided_by"],
                    "decided_at": row["decided_at"]}
