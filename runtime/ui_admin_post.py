"""POST /api/admin/*: the admin web's writes. The shared POST checks (host, token, Origin) already ran."""

import json

from . import admin_decisions, admin_preapprovals, admin_write
from .contracts import RuntimeFault

ACCEPT_PATH, PREAPPROVALS_PATH = "/api/admin/accept", "/api/admin/preapprovals"
DECISIONS_PATH = "/api/admin/decisions"
PREAPPROVAL_ACTIONS = {"create": admin_preapprovals.create, "revoke": admin_preapprovals.revoke}


class AdminPostRoutes:
    def _admin_post(self, path):
        raw = self._read_body()
        if raw is None:
            return
        try:
            data = json.loads(raw or b"{}")
        except ValueError:
            data = None
        if not isinstance(data, dict):
            self._reject(400, "Request body must be a JSON object.")
            return
        try:
            if path == ACCEPT_PATH:
                result = admin_write.accept_versions(data)
            elif path == PREAPPROVALS_PATH and data.get("action") in PREAPPROVAL_ACTIONS:
                result = PREAPPROVAL_ACTIONS[data["action"]](data)
            elif path == DECISIONS_PATH:
                result = admin_decisions.decide(data, self.server.store)
                self.server.engine.notify()
            else:
                self._reject(404, "Not found.")
                return
        except RuntimeFault as error:
            self._reject(400, str(error))
            return
        self._send_json(200, result)
