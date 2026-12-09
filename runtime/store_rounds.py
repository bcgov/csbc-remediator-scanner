"""Task claiming, planner rounds, hints and the end of a task."""

from .contracts import RuntimeFault, TERMINAL, budget_available, deadline_passed, object_only, text
from .custom_path_grant import close_summary
from .store_constants import SCAN_TOOLS
from .capabilities import VERIFY_TOOL


class RoundsMixin:
    def claim_task(self):
        with self.transaction():
            rows = self.db.execute("SELECT id FROM tasks WHERE status='queued' ORDER BY updated_at,id").fetchall()
            for row in rows:
                task = self._task(row[0])
                if deadline_passed(task, self.clock()):
                    self._finish(task["id"], "failed", "The wall-clock budget expired.")
                    continue
                self.db.execute("UPDATE tasks SET status='running',updated_at=? WHERE id=?",
                                (self.clock(), task["id"]))
                return self._task(task["id"])
            return None

    def begin_round(self, task_id):
        with self.transaction():
            task = self._task(task_id)
            self._running(task)
            if not budget_available(task["used_rounds"], task["max_rounds"]):
                raise RuntimeFault("The persisted planner round budget is exhausted.", code="budget_exhausted")
            self.db.execute("UPDATE tasks SET used_rounds=used_rounds+1 WHERE id=?", (task_id,))
            self._event(task_id, "planning",
                        f"Main Agent ({task['planner']}) reads the goal, hints, assets, and measured write-back.")

    def record_layer_reads(self, task_id, message):
        self.record_event(task_id, "layer_reads", message)

    def record_event(self, task_id, kind, message):
        with self.transaction():
            self._event(task_id, kind, message)

    def _running(self, task):
        if task["status"] != "running":
            raise RuntimeFault("A control request stopped dispatch.", "control_requested")
        if deadline_passed(task, self.clock()):
            raise RuntimeFault("The wall-clock budget expired.", code="budget_exhausted")

    def next_tick(self, task_id):
        with self.transaction():
            if self._task(task_id)["status"] == "running":
                self.db.execute("UPDATE tasks SET status='queued',updated_at=? WHERE id=?",
                                (self.clock(), task_id))
                self._event(task_id, "wake", "Write-back wakes the Main Agent for the next bounded decision.")

    def note_skip(self, task_id, message):
        """Record that the agent's invalid or duplicate proposal was skipped (the hard block is
        deactivated for now; a graduated filter is pending) and return how many have been skipped
        in this task so far, so an unlimited task cannot loop on the same bad proposal."""
        with self.transaction():
            self._event(task_id, "agent_skip", message)
            return self.db.execute("SELECT COUNT(*) FROM events WHERE task_id=? AND kind='agent_skip'",
                                   (task_id,)).fetchone()[0]

    def complete(self, task_id):
        with self.transaction():
            task = self._task(task_id)
            self._running(task)
            open_intent = self.db.execute(
                "SELECT 1 FROM nodes WHERE task_id=? AND kind='intent' "
                "AND state IN ('pending','claimed') LIMIT 1", (task_id,)).fetchone()
            measured = self.db.execute(
                "SELECT 1 FROM nodes WHERE task_id=? AND kind='intent' AND state='completed' "
                f"AND tool IN ({','.join('?' * (len(SCAN_TOOLS) + 1))}) LIMIT 1", (task_id, *SCAN_TOOLS, VERIFY_TOOL)).fetchone()
            if open_intent is not None or (task["verdict"] == "not_evaluated" and measured is None):
                raise RuntimeFault("Goal completion needs measured evaluation and an empty frontier.",
                                   code="missing_evidence")
            if task["verdict"] == "not_evaluated":  # measured scans only: honest, never a confirmation
                self.db.execute("UPDATE tasks SET verdict='undetermined' WHERE id=?", (task_id,))
            self._digest(task_id, task["app"])
            close_summary(self, task_id, "completed")
            self._finish(task_id, "completed")

    def fail(self, task_id, message, *, status="blocked"):
        with self.transaction():
            if self._task(task_id)["status"] not in TERMINAL:
                close_summary(self, task_id, f"{status}: {message}")
                self._finish(task_id, status, message)

    def add_hint(self, task_id, data):
        object_only(data, {"text"})
        hint = text(data["text"], "Hint", 240)
        with self.transaction():
            if self._task(task_id)["status"] in TERMINAL:
                raise RuntimeFault("A terminal task cannot receive new hints.")
            count = self.db.execute(
                "SELECT COUNT(*) FROM nodes WHERE task_id=? AND kind='hint'", (task_id,)).fetchone()[0]
            if count >= 20:
                raise RuntimeFault("The task hint limit is reached.")
            node_id = self._node(task_id, "hint", hint, "candidate", payload={"source": "operator"})
            self._edge(task_id, self._begin(task_id), node_id, "spawns")
            self._event(task_id, "hint", "Operator hint recorded. It is not scope approval or a stage instruction.")
            return {"id": node_id, "status": "recorded"}
