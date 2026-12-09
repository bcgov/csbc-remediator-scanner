"""The POST routes behind the 99 DEV tab (/api/dev/*), reachable only with --dev."""

import json
import time

from . import admin_authorize, agent_models, admin_write, dev_check_async, dev_spark_tunnel, dev_subject, dev_tunnel, lab_reset, portfolio
from .ui_dev_post_auto import DevAutoRoutes
from .contracts import FIXTURES, TERMINAL, RuntimeFault


class DevPostRoutes(DevAutoRoutes):
    def _dev_seed(self, data):
        fixture, count = data.get("fixture"), data.get("count")
        if fixture not in FIXTURES:
            self._reject(400, "Unknown fixture.")
        elif type(count) is not int or not 1 <= count <= 3:
            self._reject(400, "count must be an integer from 1 to 3.")
        else:
            tasks = []
            for _ in range(count):
                task = self._launch(f"DEV seed: {fixture}", "demo", fixture, False)
                deadline = time.monotonic() + 60
                while task["status"] not in TERMINAL and time.monotonic() < deadline:
                    time.sleep(0.1)
                    task = self.server.store.task(task["id"])
                tasks.append(task)
            self._send_json(200, [{"id": t["id"], "status": t["status"],
                                   "verdict": t["verdict"]} for t in tasks])

    def _dev_reset_app(self, app_id):
        """Restart an app's synthetic lab container so its state is fresh; never a non-synthetic app."""
        app = next((a for a in portfolio.load()["apps"] if a["id"] == app_id and a.get("scannable")), None)
        if app is None or app.get("data_class") != "synthetic":
            self._reject(400, "Pick a scannable application with synthetic data.")
            return
        if not lab_reset.restart(app):
            self._reject(502, "The lab container could not be restarted.")
        else:
            self._send_json(200, {"app": app["id"], "restarted": True})

    def _dev_post(self, path):
        raw = self._read_body()
        if raw is None:
            return
        try:
            data = json.loads(raw or b"{}")
        except ValueError:
            data = None
        if not isinstance(data, dict):
            self._reject(400, "Request body must be a JSON object.")
        elif path == "/api/dev/seed":
            self._dev_seed(data)
        elif path == "/api/dev/subject":
            if type(data.get("enabled")) is not bool:
                self._reject(400, "enabled must be true or false.")
            else:
                dev_subject.set_enabled(self.server.store.root, data["enabled"])
                self._send_json(200, dev_subject.status(self.server.store.root))
        elif path in ("/api/dev/lab-auto", "/api/dev/standing-accept"):
            self._dev_auto(path, data)
        elif path == "/api/dev/settings":
            settings = getattr(self.server.engine, "dev_settings", None)
            if settings is None:
                self._reject(404, "Not found.")
            else:
                try:
                    result = settings.write(data.get("key"), data.get("value"))
                except RuntimeFault as error:
                    self._reject(400, str(error))
                else:
                    admin_write.audit("dev_settings", "dev", {"key": data["key"], "value": data["value"]})
                    self._send_json(200, result)
        elif path in ("/api/dev/tunnel", "/api/dev/spark-tunnel"):
            try:
                self._send_json(200, (dev_spark_tunnel if path.endswith("spark-tunnel") else dev_tunnel).handle(data))
            except RuntimeFault as error:
                self._reject(400, str(error))
        elif path == "/api/dev/agent-models":
            self._send_json(200, agent_models.select(data))  # do_POST turns a RuntimeFault into 400
        elif path in ("/api/dev/copilot-check", "/api/dev/local-model-check"):
            try:
                self._send_json(*dev_check_async.start("local" if "local-model" in path else "copilot", self.server.store.root, data))
            except RuntimeFault as error:
                self._reject(400, str(error))
        elif path == "/api/dev/authorize-all":
            try:
                self._send_json(200, admin_authorize.authorize_all(data))
            except RuntimeFault as error:
                self._reject(400, str(error))
        elif path == "/api/dev/reset":
            if data.get("confirm") != "RESET":
                self._reject(400, 'confirm must be exactly "RESET".')
            elif any(task["status"] not in TERMINAL for task in self.server.store.tasks()):
                self._reject(409, "Finish or cancel the active tasks before resetting.")
            elif "app_id" in data:
                self._dev_reset_app(data["app_id"])
            else:
                self._send_json(200, {"deleted": self.server.store.reset()})
        else:
            self._reject(404, "Not found.")
