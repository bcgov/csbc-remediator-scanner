"""DEV-only lab auto-approval: in memory, never persisted; standing accept starts ON in DEV, lab auto OFF.

The object exists only when the engine runs with --dev. It decides one thing: a verify_candidate
approval whose engine-built scope names the synthetic lab container, at the moment it is created.
Standing accept (director order 2026-11-25) also approves every scan tool for a DEV-scannable app.
Everything else keeps waiting for the owner's click."""

import logging
import time
from pathlib import Path

from . import oc_standing, portfolio
from .capability_base import LAB_HOST, LAB_PORT, VERIFY_TOOL
from .contracts import RuntimeFault

LAB_CONTAINER = "csbc-lab-synthetic"
AUTO_NAME = "dev-lab-auto"
AUTO_NAME_STANDING = "dev-standing-accept"
RESERVED = (AUTO_NAME, AUTO_NAME_STANDING)
STANDING_TOOLS = ("scan_nmap", "scan_zap", "scan_tool", VERIFY_TOOL, "custom_path", "remediation_pr")
DEV_DATA_DIR = Path(__file__).resolve().parents[1] / "ops" / "runtime"
LAYER_CHECK_SECONDS = 5
STANDING_LAYERS = ("identity", "workflow", "knowledge", "capabilities")  # governance stays human-only
LOG = logging.getLogger("csbc.runtime")
FRESH_SECONDS = 5  # "at creation time": only a row made just now, never an older pending one


class LabAuto:
    def __init__(self, data_dir=None):
        self.enabled = False
        self.standing_allowed = data_dir is not None and Path(data_dir).resolve() == DEV_DATA_DIR
        self.layers_checked = 0.0
        self.standing = self.standing_allowed  # director order 2026-11-25: ON at start in DEV; the switch can turn it OFF

    def set_standing(self, enabled):
        """Run-scoped, in memory; only in the configured DEV data dir."""
        self.standing = enabled is True and self.standing_allowed

    def accept_changed_layers(self):
        """Standing accept, DEV only: a door layer file 'changed since accepted' is accepted through the same
        writer as the Admin accept button (and its audit line). Governance is human-only."""
        if not self.standing or time.monotonic() - self.layers_checked < LAYER_CHECK_SECONDS:
            return 0
        self.layers_checked = time.monotonic()
        from . import admin_data, admin_write
        count = 0
        try:
            for layer in admin_data.layers_report()["layers"]:
                for row in layer["files"]:
                    if layer["id"] in STANDING_LAYERS and row["state"] == admin_data.CHANGED:
                        data = {"name": AUTO_NAME_STANDING, "confirm": True, "layer": layer["id"], "path": row["path"]}
                        count += admin_write.accept_versions(data)["accepted"]
        except (RuntimeFault, OSError, ValueError):
            LOG.exception("standing layer accept skipped")
        return count

    def layers_open(self):
        return self.standing

    def _standing_app_ok(self, store, task_id):
        """Only a portfolio app marked scannable with synthetic data (or no app: the synthetic lab)."""
        app_id = store.task(task_id).get("app")
        try:
            apps = portfolio.load()["apps"]
        except RuntimeFault:
            return False
        return app_id is None or any(a["id"] == app_id and a.get("scannable")
                                     and a.get("data_class") == "synthetic" for a in apps)

    def set(self, enabled):
        self.enabled = enabled is True

    def _lab_match(self, scope, intent):
        if (not self.enabled or not isinstance(scope, dict) or scope.get("tool") != VERIFY_TOOL
                or intent["tool"] != VERIFY_TOOL or scope.get("lab_container") != LAB_CONTAINER):
            return False
        target = scope.get("target")
        return isinstance(target, dict) and target.get("url") == f"http://{LAB_HOST}:{LAB_PORT}"

    def decide(self, store, task_id, intent, scope):
        """True when this approval was approved here; False when it must wait for a person."""
        name, detail = AUTO_NAME_STANDING, None
        if self.standing and oc_standing.is_oc_app(store, task_id):
            if intent["tool"] not in STANDING_TOOLS:
                return False
            detail = oc_standing.DETAIL
        elif self.standing and intent["tool"] in STANDING_TOOLS and self._standing_app_ok(store, task_id):
            pass
        elif not self._lab_match(scope, intent):
            return False
        else:
            name = AUTO_NAME
        for row in store.approvals("pending"):
            if (row["task_id"] == task_id and row["intent_id"] == intent["id"] and row["tool"] == intent["tool"]
                    and (name == AUTO_NAME_STANDING or store.clock() - row["created_at"] <= FRESH_SECONDS)):
                try:
                    store.decide_approval(row["id"], "approve", name, auto=True, detail=detail)
                except RuntimeFault:
                    return False
                return True
        return False
