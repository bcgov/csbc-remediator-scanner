"""The token-protected GET routes of the JSON API (the /api/dev/* ones need --dev)."""

import os

from . import admin_data, agent_models, custom_path_grant, dev_check_async, dev_copilot_check, dev_spark_tunnel, dev_subject, dev_tunnel, health, portfolio, report_store, task_diagram, task_row_extras
from .capabilities import GATE_SHADOW_ENV, LAB_HOST, LAB_PORT, VERIFY_TOOL
from .contracts import FIXTURES, PLANNERS, RuntimeFault, decode_json
from .ui_view_data import (GATE_BINARY, PROVIDERS_CONFIG, PROXY_BINARY, flat_graph,
                           graph_extras, layers_payload)


APPROVAL_EVENT_KINDS = ("approval_preapproved", "approval_granted")  # shown on the run: who allowed it


class ApiGetRoutes:
    def _public_task(self, task):
        """The container name is for the engine; only the DEV tab may read it back."""
        task = task if self.server.dev else {key: value for key, value in task.items() if key != "target"}
        return {**task, "verification": self._verification_counts(task["id"]),
                "own_path": custom_path_grant.own_path(self.server.store.db, task["id"])}

    def _verification_counts(self, task_id):
        """Verification ATTEMPTS by their own recorded verdict; read as stored, not deduplicated."""
        store = self.server.store
        with store.lock:
            rows = store.db.execute(
                "SELECT e.body FROM evidence e JOIN nodes n ON n.id=e.intent_id "
                "WHERE e.task_id=? AND n.tool=?", (task_id, VERIFY_TOOL)).fetchall()
        verdicts = [decode_json(row[0]).get("verdict") for row in rows]  # bodies are validated JSON at write-back
        return {"checked": len(verdicts), "confirmed": verdicts.count("confirmed"),
                "not_reproduced": verdicts.count("not_reproduced")} if verdicts else None

    def _get_dev(self, path):
        store, auto = self.server.store, getattr(self.server.engine, "lab_auto", None)
        if path == "/api/dev/info":
            self._send_json(200, {"dev": True, "data_dir": str(store.root),
                                  "port": self.server.server_port, "counts": store.counts(),
                                  "fixtures": list(FIXTURES), "planners": ["demo"],
                                  "lab_auto": getattr(auto, "enabled", False), "standing_accept": getattr(auto, "standing", False), "standing_accept_allowed": getattr(auto, "standing_allowed", False),
                                  "settings": getattr(getattr(self.server.engine, "dev_settings", None), "all", lambda: {})()})
        elif path == "/api/dev/connection":
            self._send_json(200, {
                "store_open": store.db is not None, "data_dir_writable": os.access(store.root, os.W_OK),
                "copilot_cli_on_path": bool(dev_copilot_check.binary()),
                "rust_proxy_binary_built": PROXY_BINARY.is_file(), "rust_gate_binary_built": GATE_BINARY.is_file(),
                "rust_gate_shadow_mode": os.environ.get(GATE_SHADOW_ENV) == "1",
                "rust_gate_enforcing": os.environ.get(GATE_SHADOW_ENV) != "1",
                "dev_providers_config_present": PROVIDERS_CONFIG.is_file()})
        else:
            self._send_json(200, dev_tunnel.status() if path == "/api/dev/tunnel" else dev_spark_tunnel.status() if path == "/api/dev/spark-tunnel" else dev_check_async.last("copilot" if path == "/api/dev/copilot-check" else "local", store.root) if path in ("/api/dev/copilot-check", "/api/dev/local-model-check") else dev_subject.status(store.root))

    def _get_task_detail(self, path):
        task_id = path[len("/api/tasks/"):]
        try:
            task = self.server.store.task(task_id)
            graph = self.server.store.graph(task_id)
        except RuntimeFault as error:
            self._reject(404, str(error))
            return
        notes = [event["message"] for event in self.server.store.events(task_id)
                 if event["kind"] in APPROVAL_EVENT_KINDS]
        self._send_json(200, {"task": self._public_task(task), "approval_notes": notes, **task_diagram.extras(self.server.store, task_id, self.server.token),
                              "graph": flat_graph(graph["exploration"]), "coverage": graph["coverage"], **graph_extras(graph)})

    def _get_api(self, path):
        if path in ("/api/dev/info", "/api/dev/connection", "/api/dev/subject", "/api/dev/tunnel", "/api/dev/spark-tunnel", "/api/dev/copilot-check",
                    "/api/dev/local-model-check"):
            self._get_dev(path)
        elif path == "/api/options":
            self._send_json(200, {"fixtures": list(FIXTURES), "planners": list(PLANNERS),
                                  "lab": {"host": LAB_HOST, "port": LAB_PORT}, "agents": agent_models.agents(self.server.store.root),
                                  **portfolio.public_view(portfolio.load())})
        elif path == "/api/health":
            self._send_json(200, health.build(self.server))
        elif path == "/api/admin/layers":
            self._send_json(200, admin_data.layers_report())
        elif path == "/api/admin/preapprovals":
            self._send_json(200, admin_data.preapprovals_report())
        elif path == "/api/layers":
            self._send_json(200, layers_payload())
        elif path == "/api/tasks":
            self._send_json(200, [{**self._public_task(task), **task_row_extras.extras(self.server.store, task["id"])} for task in self.server.store.tasks()])
        elif path == "/api/approvals":
            status = self.path.partition("?status=")[2] or None
            if status not in (None, "pending", "approved", "denied", "consumed"):
                self._reject(400, "status must be pending, approved, denied or consumed.")
                return
            self._send_json(200, self.server.store.approvals(status))
        elif path == "/api/reports":
            self._send_json(200, report_store.listing(self.server.store))
        elif path.startswith("/api/reports/"):
            try:
                self._send_json(200, report_store.read(self.server.store, path[len("/api/reports/"):],
                                                       self.server.dev))
            except RuntimeFault as error:
                self._reject(404, str(error))
        elif path.startswith("/api/tasks/"):
            self._get_task_detail(path)
        else:
            self._reject(404, "Not found.")
