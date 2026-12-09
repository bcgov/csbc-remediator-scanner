"""Queueing and claiming the intents a planner proposes."""

import json
import uuid

from . import capabilities, scan_active as active
from .contracts import RuntimeFault, budget_available
from .custom_path_grant import record_step
from .store_constants import SCAN_TOOLS, _allowed_tools, new_id


class IntentsMixin:
    def pending(self, task_id):
        with self.lock:
            row = self.db.execute(
                "SELECT * FROM nodes WHERE task_id=? AND kind='intent' AND state='pending' "
                "ORDER BY priority DESC,id LIMIT 1", (task_id,)).fetchone()
            return dict(row) if row else None

    def _asset_id(self, app, key):
        return uuid.uuid5(uuid.NAMESPACE_URL, f"csbc-fixture:{app}:{key}").hex

    def planned_assets(self, task_id, tool):
        """Asset IDs a registered tool will anchor, known before any asset row exists."""
        task = self.task(task_id)
        return frozenset(self._asset_id(task["app"], key) for key in capabilities.get(tool).asset_keys(task))

    def plan_targets(self, task_id):
        tools = _allowed_tools(self.task(task_id))
        return {tool: sorted(self.planned_assets(task_id, tool)) for tool in tools}

    def _mode(self, task, tool, payload):
        if tool == "scan_tool":
            return (payload or {}).get("mode")
        return active.resolve_mode(task["app"], (payload or {}).get("mode")) if tool == "scan_zap" else None

    def _done_modes(self, task, tool):
        rows = self.db.execute("SELECT payload FROM nodes WHERE task_id=? AND kind='intent' AND state='completed' "
                               "AND tool=?", (task["id"], tool)).fetchall()
        return {self._mode(task, tool, json.loads(r["payload"])) for r in rows}

    def _completed_signatures(self, task_id):
        """(tool, set of anchored assets) of every completed intent in this task."""
        result = set()
        for row in self.db.execute(
                "SELECT id,tool FROM nodes WHERE task_id=? AND kind='intent' AND state='completed'",
                (task_id,)).fetchall():
            anchored = frozenset(item[0] for item in self.db.execute(
                "SELECT asset_id FROM anchors WHERE task_id=? AND node_id=?", (task_id, row["id"])))
            result.add((row["tool"], anchored))
        return result

    def enqueue(self, task_id, tool, payload=None):
        why = (payload or {}).get("why")  # own-path marker: checked below, never stored in the payload
        payload = {k: v for k, v in payload.items() if k != "why"} if why is not None else payload
        scan_why = (payload or {}).get("scan_why")  # why the agent chose this scan; shown in the task diagram
        with self.transaction():
            task = self._task(task_id)
            self._running(task)
            capabilities.get(tool)  # raises RuntimeFault for a wholly unknown tool id
            verify = tool in (capabilities.VERIFY_TOOL, capabilities.REMEDIATION_TOOL)  # gated steps after a scan
            if tool not in _allowed_tools(task) and not (verify and task["target"]):
                raise RuntimeFault(f"Main Agent proposed '{tool}', which is not a planned tool for this task.",
                                   code="invalid_agent_decision")
            done = self._completed_signatures(task_id)
            if verify:  # one verification per hypothesis: the step budget bounds how many
                if not any(name in SCAN_TOOLS for name, _ in done):
                    raise RuntimeFault("Verification needs a completed scan of this task.",
                                       code="missing_evidence")
            elif (tool, self.planned_assets(task_id, tool)) in done and self._mode(task, tool, payload) in self._done_modes(task, tool):
                raise RuntimeFault(f"Main Agent proposed '{tool}' again for an asset set it already "
                                   "completed; vary the route or move on.", code="invalid_agent_decision")
            if tool == "evaluate_fixture" and not any(name == "observe_fixture" for name, _ in done):
                raise RuntimeFault("Evaluation needs this task's measured fixture observation.",
                                   code="missing_evidence")
            intent_id = self._node(task_id, "intent", tool.replace("_", " "), "pending", tool=tool, payload=payload)
            self._edge(task_id, self._goal(task_id), intent_id, "spawns")
            if why is not None:
                record_step(self, task, tool, why, intent_id)
            if scan_why:
                self._event(task_id, "agent_why", json.dumps({"tool": tool, "mode": payload.get("mode"), "why": scan_why}))
            self._event(task_id, "intent", f"Main Agent added {tool} to the frontier.")
            return intent_id

    def claim_intent(self, task_id, intent_id):
        with self.transaction():
            task = self._task(task_id)
            self._running(task)
            if not budget_available(task["used_steps"], task["max_steps"]):
                raise RuntimeFault("The persisted capability attempt budget is exhausted.", code="budget_exhausted")
            claim = new_id()
            changed = self.db.execute(
                "UPDATE nodes SET state='claimed',claim=?,last_heartbeat_at=? WHERE id=? AND task_id=? "
                "AND kind='intent' AND state='pending'",
                (claim, self.clock(), intent_id, task_id)).rowcount
            if changed != 1:
                raise RuntimeFault("Intent was already claimed or does not belong to this task.")
            self.db.execute("UPDATE tasks SET used_steps=used_steps+1 WHERE id=?", (task_id,))
            self._event(task_id, "claimed", "The capability worker claimed one intent; no other agent was started.")
            return claim
