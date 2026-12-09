"""Start, pause, resume and cancel requests and how they settle."""

from .contracts import RuntimeFault, TERMINAL, deadline_passed, task_deadline
from .custom_path_grant import close_summary

# Planners that send the task off this machine: each needs explicit consent (key consent_<planner>).
CONSENT_TARGETS = {"copilot": "GitHub Copilot", "claude": "Anthropic (Claude CLI login)"}


class TaskControlMixin:
    def _finish(self, task_id, status, error=None):
        close_summary(self, task_id, status)  # idempotent: a no-op if complete()/fail() already wrote one
        self.db.execute("UPDATE tasks SET status=?,error=?,updated_at=? WHERE id=?",
                        (status, error, self.clock(), task_id))
        self.db.execute(
            "UPDATE nodes SET state=? WHERE task_id=? AND kind='goal'",
            ("evaluated" if status == "completed" else status, task_id))
        self.db.execute(
            "UPDATE nodes SET state=? WHERE task_id=? AND kind='intent' AND state='pending'",
            (status if status != "completed" else "blocked", task_id))
        self.db.execute(
            "UPDATE nodes SET state='interrupted',claim=NULL WHERE task_id=? AND state='claimed'",
            (task_id,))
        self.db.execute("UPDATE nodes SET state='closed' WHERE task_id=? AND kind='begin'", (task_id,))
        # A task that ends can never run a pending OR already-approved (not yet consumed) approval:
        # close it as denied, so a late approve is a conflict and the UI cannot show a dead task as approved.
        self.db.execute("UPDATE approvals SET status='denied',decided_at=? "
                        "WHERE task_id=? AND status IN ('pending','approved')", (self.clock(), task_id))
        self._event(task_id, status, error or f"Task {status}; owner acceptance remains pending.")

    def control(self, task_id, action, *, consent=False):
        """start, resume, pause, or cancel. A copilot task sends its context off this machine, so it
        never starts or resumes without consent=True, which is recorded as an event."""
        with self.transaction():
            task = self._task(task_id)
            status, now = task["status"], self.clock()
            if action in {"start", "resume"} and task["planner"] in CONSENT_TARGETS and consent is not True:
                raise RuntimeFault(f"Explicit consent is required to start or resume a {task['planner']} task.",
                                   "consent_required")
            if action == "start" and status == "created":
                self.db.execute(
                    "UPDATE tasks SET status='queued',started_at=?,deadline=?,updated_at=? WHERE id=?",
                    (now, task_deadline(now, task["max_seconds"]), now, task_id))
            elif action == "resume" and status == "paused":
                if deadline_passed(task, now):
                    self._finish(task_id, "failed", "The wall-clock budget expired, including paused time.")
                    return self._task(task_id)
                self.db.execute("UPDATE tasks SET status='queued',updated_at=? WHERE id=?", (now, task_id))
            elif action == "pause" and status in {"queued", "running"}:
                self.db.execute("UPDATE tasks SET status=?,updated_at=? WHERE id=?",
                                ("pausing" if status == "running" else "paused", now, task_id))
            elif action == "cancel" and status not in TERMINAL | {"cancelling"}:
                if status in {"running", "pausing"}:
                    self.db.execute("UPDATE tasks SET status='cancelling',updated_at=? WHERE id=?",
                                    (now, task_id))
                else:
                    self._finish(task_id, "cancelled")
            else:
                raise RuntimeFault(f"Cannot {action} a task in state {status}.")
            self._event(task_id, "control", f"Operator requested {action}; this grants no target permission.")
            if consent is True and action in {"start", "resume"} and task["planner"] in CONSENT_TARGETS:
                self._event(task_id, "consent", "Operator consented that this task's goal and graph are sent to "
                            f"{CONSENT_TARGETS[task['planner']]}.")
            return self._task(task_id)

    def settle_control(self, task_id):
        with self.transaction():
            status = self._task(task_id)["status"]
            if status == "cancelling":
                self._finish(task_id, "cancelled")
                return True
            if status == "pausing":
                self.db.execute("UPDATE tasks SET status='paused',updated_at=? WHERE id=?",
                                (self.clock(), task_id))
                self._event(task_id, "paused", "Task paused after the current bounded operation.")
                return True
            return status != "running"
