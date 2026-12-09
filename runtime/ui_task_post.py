"""POST routes for tasks: launch, pause/resume/cancel, and the human approval decision."""

import json

from .contracts import RuntimeFault
from .ui_view_data import APPROVER_LABEL


class TaskPostRoutes:
    def _decide(self, approval_id, data):
        """The human gate: only a request carrying the token and the right Origin reaches here,
        and only a person clicking in the UI sends it. The planner has no path to this route.
        The approver is a label for the record, not an identity: the token holder is the one
        local operator."""
        decision, approver = data.get("decision"), data.get("approver")
        if decision not in ("approve", "deny"):
            self._reject(400, "decision must be approve or deny.")
        elif not isinstance(approver, str) or not APPROVER_LABEL.fullmatch(approver.strip()):
            self._reject(400, "approver must be 1 to 64 letters, digits, spaces or @ _ . -")
        else:
            try:
                row = self.server.store.decide_approval(approval_id, decision, approver.strip())
            except RuntimeFault as error:
                self._reject({"conflict": 409, "not_found": 404}.get(error.code, 400), str(error))
                return
            self.server.engine.notify()
            self._send_json(200, row)

    def _control(self, task_id, data):
        claude = self.server.store.task(task_id)["planner"] == "claude"
        key = "consent_claude" if claude else "consent_copilot"
        action, consent = data.get("action"), data.get(key, False)
        if action not in ("pause", "resume", "cancel"):
            self._reject(400, "action must be pause, resume or cancel.")
        elif not isinstance(consent, bool):
            self._reject(400, f"{key} must be true or false.")
        else:
            task = self.server.store.control(task_id, action, consent=consent)
            self.server.engine.notify()
            self._send_json(200, {"id": task["id"], "status": task["status"],
                                  "verdict": task["verdict"]})

    def _task_post(self, path):
        control = path.startswith("/api/tasks/") and path.endswith("/control")
        decision = path.startswith("/api/approvals/")
        if path != "/api/tasks" and not control and not decision:
            self._reject(404, "Not found.")
            return
        raw = self._read_body()
        if raw is None:
            return
        try:
            data = json.loads(raw or b"{}")
        except ValueError:
            self._reject(400, "Invalid JSON body.")
            return
        if not isinstance(data, dict):
            self._reject(400, "Request body must be a JSON object.")
        elif decision:
            self._decide(path[len("/api/approvals/"):], data)
        elif control:
            try:
                self._control(path[len("/api/tasks/"):-len("/control")], data)
            except RuntimeFault as error:
                self._reject(400, str(error))
        else:
            self._launch_from(data)
