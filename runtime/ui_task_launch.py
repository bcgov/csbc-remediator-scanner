"""POST /api/tasks: launching a task from a portfolio app (the user screen) or, only on a --dev
server, from a raw goal and lab container (the DEV tab)."""

from . import portfolio
from .__main__ import create_task
from .cli_run import DEFAULT_APP
from .contracts import RuntimeFault
from .store_task_control import CONSENT_TARGETS

PICK_FROM_PORTFOLIO = "Pick an application from the portfolio."


class TaskLaunchRoutes:
    def _launch(self, goal, planner, fixture, consent, lab_container=None, app=DEFAULT_APP, executor=None):
        """Create and queue a task, then wake the engine; consent is never defaulted."""
        server = self.server
        if server.engine.error:
            raise RuntimeFault(server.engine.error, "engine_stopped")
        if planner in CONSENT_TARGETS and consent is not True:
            # Refuse before creating the task, so a refused launch leaves no orphan in "created".
            raise RuntimeFault(f"Explicit consent is required to start or resume a {planner} task.",
                               "consent_required")
        task = create_task(server.store, goal, planner, fixture, lab_container, app)
        if executor:
            server.store.record_disclosure(task["id"], executor)
        task = server.store.control(task["id"], "start", consent=consent)
        server.engine.notify()
        return task

    def _launch_arguments(self, data):
        """(goal, fixture, lab_container, app, executor) for this request, or a RuntimeFault."""
        if "app_id" in data:
            app, goal, lab_container, executor = portfolio.launch_request(data, portfolio.load())
            return goal, portfolio.DEFAULT_FIXTURE, lab_container, app["id"], executor
        lab_container = data.get("lab_container") or None
        if not self.server.dev:
            raise RuntimeFault(PICK_FROM_PORTFOLIO, "invalid_request")
        if lab_container is not None and not isinstance(lab_container, str):
            raise RuntimeFault("lab_container must be a string.", "invalid_request")
        return data.get("goal"), data.get("fixture"), lab_container, DEFAULT_APP, None

    def _launch_from(self, data):
        key = "consent_claude" if data.get("planner") == "claude" else "consent_copilot"
        consent = data.get(key, False)
        if not isinstance(consent, bool):
            self._reject(400, f"{key} must be true or false.")
            return
        try:
            goal, fixture, lab_container, app, executor = self._launch_arguments(data)
            task = self._launch(goal, data.get("planner"), fixture, consent, lab_container, app, executor)
        except RuntimeFault as error:
            self._reject(503 if error.code == "engine_stopped" else 400, str(error))
            return
        self._send_json(202, {"id": task["id"], "status": task["status"], "verdict": task["verdict"]})
