"""The health report: one status per architecture layer, the engine, and the agents."""

import os
import shutil
import time

from tools import layer_proxy
from . import health_sanitize, portfolio
from .capabilities import GATE_SHADOW_ENV
from .contracts import PLANNERS
from .health_checks import UNKNOWN, binary_check, check, database_check, engine_check, file_check, worst
from .health_checks_layers import (agent_checks, door_reads_check, lab_check, manifest_check,
                                   pending_check, preapproval_check)
from .ui_view_data import GATE_BINARY

ROOT = layer_proxy.ROOT
PREAPPROVALS = ROOT / "governance" / "preapprovals.json"
LAYER_FILES = {"identity": "identity/AGENTS.md", "workflow": "CONTEXT.md", "knowledge": "knowledge/index.md",
               "capabilities": "config/tools.json", "governance": "governance/rules.md"}
LAYER_TITLES = {"identity": "Identity", "workflow": "Workflow", "knowledge": "Knowledge",
                "capabilities": "Capabilities", "governance": "Governance"}


def _lab_checks():
    """One check per scannable app in the portfolio (a broken portfolio is reported by the launch screen)."""
    try:
        apps = [app for app in portfolio.load()["apps"] if app.get("scannable") and app.get("lab_container")]
    except Exception:
        apps = []
    return [lab_check(f"Scan target: {app['name']}", app["lab_container"]) for app in apps] or [
        check("Scan target", UNKNOWN, "no scannable app in the portfolio")]


def _door_checks(layer):
    return [manifest_check(layer, layer_proxy.MANIFEST, ROOT), door_reads_check(layer, layer_proxy.READ_LOG)]


def build(server):
    store, enforcing = server.store, os.environ.get(GATE_SHADOW_ENV) != "1"
    layers = {
        "identity": _door_checks("identity"),
        "workflow": [engine_check(server.engine), database_check(store)] + _door_checks("workflow"),
        "knowledge": _door_checks("knowledge"),
        "capabilities": [binary_check("Rust gate", GATE_BINARY, enforcing)] + _lab_checks(),
        "governance": [pending_check(store), preapproval_check(PREAPPROVALS)],
    }
    report = []
    for layer, checks in layers.items():
        checks = [file_check("Layer file", ROOT / LAYER_FILES[layer])] + checks
        report.append({"id": layer, "title": LAYER_TITLES[layer], "checks": checks,
                       "status": worst(item["status"] for item in checks)})
    ops = health_sanitize.checks(store)  # operations health: lock, scratch, stuck tasks, graph size
    report.append({"id": "operations", "title": "Operations", "checks": ops,
                   "status": worst(item["status"] for item in ops)})
    return {"checked_at": time.time(), "layers": report, "agents": agent_checks(PLANNERS, shutil.which)}
