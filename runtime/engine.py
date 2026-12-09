"""Event-driven runtime around the bounded execution kernel (tools/engine.py)."""

import logging
import sqlite3
import threading

from .contracts import RuntimeFault
from .engine_tick import EngineTick
from .engine_watchdog import EngineWatchdog
from .claude_planner import ClaudePlanner
from .main_agent import ChatPlanner, CopilotPlanner, DemoPlanner
from .report_store import ReportWorker

LOG = logging.getLogger("csbc.runtime")


class Engine(EngineWatchdog, EngineTick):
    def __init__(self, store):
        self.store = store
        self.planners = {"demo": DemoPlanner(), "copilot": CopilotPlanner(), "local": ChatPlanner(),
                         "claude": ClaudePlanner()}
        self.wake = threading.Event()
        self.stop = threading.Event()
        self.thread = None
        self.error = None
        self.lab_auto = None  # a LabAuto only when the server runs with --dev
        self.dev_settings = None  # a DevSettings only when the server runs with --dev
        self.reports = ReportWorker(store.root)

    def start(self):
        if self.thread is not None:
            raise RuntimeFault("The Engine is already started.")
        from . import health_sanitize
        health_sanitize.sweep(self.store)  # clear orphaned scratch from a prior run before serving
        self.reports.start()
        self.thread = threading.Thread(target=self._run, name="csbc-engine", daemon=False)
        self.thread.start()

    def notify(self):
        self.wake.set()

    def close(self):
        self.stop.set()
        self.wake.set()
        if self.thread is not None:
            self.thread.join(timeout=5)
            if self.thread.is_alive():
                raise RuntimeFault("The Engine has not drained; its store must remain open.")
        self.store.interrupt_unsettled(
            "Engine stopped before this task settled. No claimed work was replayed; review and create a new task.")

    def _run(self):
        try:
            while not self.stop.is_set():
                self.wake.wait(timeout=0.5)
                self.wake.clear()
                if self.stop.wait(0.15):
                    break
                self.store.expire_leases()
                if self.lab_auto is not None:
                    self.lab_auto.accept_changed_layers()  # DEV standing accept only; throttled
                task = self.store.claim_task()
                if task is not None:
                    self.tick(task)
                    self.reports.wake.set()
                    self.notify()
        except (sqlite3.Error, OSError, RuntimeFault):
            self.error = "Runtime storage failed. Dispatch is stopped; inspect the local log."
            self.stop.set()
            LOG.exception("Runtime stopped; no task payload or model response is logged")
