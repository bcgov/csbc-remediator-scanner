"""Heartbeats, lease expiry and the permit check for a claimed intent."""

from .contracts import LEASE_SECONDS, TERMINAL, deadline_passed


class LeasesMixin:
    def heartbeat(self, task_id, intent_id, claim, *, until=None):
        """Refresh a live lease. Refuse (False) unless progress is still allowed.

        Refused: task not running or pausing or cancelling, clock at or past the task deadline
        or the optional per-intent cap `until`, or a claim token that no longer matches."""
        with self.transaction():
            task = self._task(task_id)
            now = self.clock()
            if (task["status"] not in ("running", "pausing", "cancelling")
                    or deadline_passed(task, now)
                    or (until is not None and now >= until)):
                return False
            return self.db.execute(
                "UPDATE nodes SET last_heartbeat_at=? WHERE id=? AND task_id=? "
                "AND kind='intent' AND state='claimed' AND claim=?",
                (self.clock(), intent_id, task_id, claim)).rowcount == 1

    def expire_leases(self):
        """Interrupt claimed intents without a heartbeat for longer than the lease.

        Ambiguous work is never replayed: the claim token is cleared so a late write-back is
        refused, and the task becomes interrupted. Returns the expired intent IDs."""
        with self.transaction():
            now = self.clock()
            rows = self.db.execute(
                "SELECT id,task_id FROM nodes WHERE kind='intent' AND state='claimed' "
                "AND (last_heartbeat_at IS NULL OR ?-last_heartbeat_at>?) ORDER BY rowid",
                (now, LEASE_SECONDS)).fetchall()
            for row in rows:
                self.db.execute("UPDATE nodes SET state='interrupted',claim=NULL WHERE id=?",
                                (row["id"],))
                self._event(row["task_id"], "lease_expired",
                            f"Worker lease expired after {LEASE_SECONDS} seconds without a heartbeat. "
                            "The claim token is invalid; no work will be replayed.")
            for task_id in sorted({row["task_id"] for row in rows}):
                if self._task(task_id)["status"] not in TERMINAL:
                    self._finish(task_id, "interrupted",
                                 "Worker lease expired. No claimed work was replayed; "
                                 "review and create a new task.")
            return [row["id"] for row in rows]

    def permits(self, task_id, intent_id, claim):
        with self.lock:
            task = self._task(task_id)
            row = self.db.execute("SELECT state,claim FROM nodes WHERE id=? AND task_id=?",
                                  (intent_id, task_id)).fetchone()
            return (task["status"] == "running" and not deadline_passed(task, self.clock())
                    and row is not None and row["state"] == "claimed" and row["claim"] == claim)
