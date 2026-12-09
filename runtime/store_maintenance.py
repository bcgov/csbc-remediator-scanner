"""Counting, resetting and crash-recovery methods of the store."""


class MaintenanceMixin:
    # Child tables first, so foreign keys hold while deleting.
    _RESET_ORDER = ("approvals", "anchors", "evidence", "events", "edges", "asset_edges",
                    "nodes", "assets", "tasks")

    def counts(self):
        with self.lock:
            return {name: self.db.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
                    for name in ("tasks", "nodes", "edges", "assets", "anchors",
                                 "evidence", "events", "approvals")}

    def reset(self):
        """Delete every row (DEV tab only) in one transaction; the schema is untouched."""
        with self.transaction():
            return {name: self.db.execute(f"DELETE FROM {name}").rowcount
                    for name in self._RESET_ORDER}

    def _event(self, task_id, kind, message):
        self.db.execute("INSERT INTO events(task_id,kind,message,created_at) VALUES(?,?,?,?)",
                        (task_id, kind, message, self.clock()))

    def interrupt_unsettled(self, reason=(
            "Server restarted. No claimed work was replayed; review and create a new task.")):
        with self.transaction():
            rows = self.db.execute(
                "SELECT id FROM tasks WHERE status IN ('queued','running','pausing','cancelling',"
                "'awaiting_approval')").fetchall()
            for row in rows:
                self._finish(row[0], "interrupted", reason)
