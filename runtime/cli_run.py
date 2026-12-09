"""Creating a task and driving it to the end (the code behind `runtime run`)."""

import sys
import time

from .cli_show import show
from .contracts import TERMINAL
from .engine import Engine


DEFAULT_APP = "demo-lab"  # the app id of a task launched without a portfolio entry


def create_task(store, goal, planner, fixture, lab_container=None, app=DEFAULT_APP):
    """Create (but do not start) a task; shared by the CLI and the server."""
    data = {"goal": goal, "app": app, "fixture": fixture, "planner": planner}
    if lab_container:
        data["target"] = {"lab_container": lab_container}
    return store.create(data)


def run_to_completion(store, goal, planner, fixture, consent_copilot, lab_container=None):
    """Create a task and drive it to a terminal state. The one code path behind
    `runtime run`; the server uses create_task and its own long-lived engine."""
    task = create_task(store, goal, planner, fixture, lab_container)
    store.control(task["id"], "start", consent=consent_copilot)
    engine = Engine(store)
    engine.start()
    try:
        while (store.task(task["id"])["status"] not in TERMINAL | {"awaiting_approval"}
               and engine.error is None):
            time.sleep(0.1)
        final = store.task(task["id"])
    finally:
        engine.close()
    # engine.close() settles an unfinished task, so keep the waiting snapshot for the caller.
    return final if final["status"] == "awaiting_approval" else store.task(task["id"])


def run(store, args):
    task = run_to_completion(store, args.goal, args.planner, args.fixture,
                             args.consent_copilot, args.lab_container)
    if task["status"] == "awaiting_approval":
        print(f"Task {task['id']} needs owner approval before the scan runs. The command line cannot "
              "approve it, so it stops here without scanning. Start the task from the web UI "
              "(python3 -m runtime serve --dev) and approve it there.", file=sys.stderr)
        return 3
    show(store, task["id"])
    return 0 if task["status"] == "completed" else 1
