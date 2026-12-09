"""The human approval gate in front of an intent."""

import hashlib
import json

from .contracts import AWAITING_APPROVAL, RuntimeFault, decode_json
from .store_constants import new_id
from .store_preapproval import find_match


class ApprovalGateMixin:
    @staticmethod
    def _canonical(scope):
        return json.dumps(scope, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                          allow_nan=False)

    @staticmethod
    def _approval(row):
        result = dict(row)
        result["scope"] = decode_json(result["scope"])
        return result

    def _record_request(self, task_id, intent, scope, match):
        """Insert the approval row: 'approved' by a matching pre-approval, else 'pending' for a person."""
        encoded, now = self._canonical(scope), self.clock()
        status, decided_by, decided_at = ("approved", match["approver"], now) if match else ("pending", None, None)
        self.db.execute(
            "INSERT INTO approvals(id,task_id,intent_id,tool,scope,scope_sha256,status,decided_by,decided_at,"
            "created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (new_id(), task_id, intent["id"], intent["tool"], encoded,
             hashlib.sha256(encoded.encode("utf-8")).hexdigest(), status, decided_by, decided_at, now))
        chosen = f" Scan mode: {scope.get('mode') or 'baseline'}; tool: {scope.get('tool')}." if intent["tool"] in ("scan_zap", "scan_nmap", "scan_tool") else ""
        if match:
            self._event(task_id, "approval_preapproved",
                        f"{intent['tool']} allowed by pre-approval {match['id']!r} from {match['approver']!r}.{chosen}")
        else:
            self._event(task_id, "approval_requested",
                        f"Human approval requested for {intent['tool']}; nothing runs until it is decided.{chosen}")

    def gate_intent(self, task_id, intent, scope):
        """'ok' when the intent may be claimed, 'waiting' while a human decision is pending.
        scope is None for tools that need no approval. Denied or consumed approvals fail closed."""
        if scope is None:
            return "ok"
        with self.transaction():
            row = self.db.execute("SELECT * FROM approvals WHERE task_id=? AND intent_id=?",
                                  (task_id, intent["id"])).fetchone()
            if row is None:
                self._running(self._task(task_id))
                match = find_match(intent["tool"], scope, self.clock())
                self._record_request(task_id, intent, scope, match)
                if match:
                    return "ok"
            elif row["status"] == "denied":
                raise RuntimeFault("The owner denied this scan.", "approval_denied")
            elif row["status"] == "consumed":
                raise RuntimeFault("This approval was already used; request a new task.", "approval_consumed")
            elif row["status"] == "approved":
                return "ok"
            self.db.execute("UPDATE tasks SET status=?,updated_at=? WHERE id=? AND status='running'",
                            (AWAITING_APPROVAL, self.clock(), task_id))
            return "waiting"
