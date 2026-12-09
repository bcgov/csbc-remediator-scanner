"""Gate for the remediation_pr capability: the one repo an app names in config/portfolio.json, the
owner policy in config/tools.json, and the scope a person (or DEV standing accept) approves."""

import json
import re
from pathlib import Path

from . import portfolio
from .contracts import RuntimeFault

TOOL = "remediation_pr"
CATALOG = Path(__file__).resolve().parents[1] / "config" / "tools.json"
REPO = re.compile(r"([A-Za-z0-9][A-Za-z0-9-]*)/[A-Za-z0-9][A-Za-z0-9._-]*")
SAFE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
REQUIRED = ("repo", "base", "path", "fixed_lab", "fixed_container", "fixed_port", "compose")


def refused():
    return RuntimeFault("The remediation request was refused by the gate.", "invalid_request")


def policy():
    try:
        return json.loads(CATALOG.read_text(encoding="utf-8"))["gated_capabilities"][TOOL]
    except (OSError, ValueError, KeyError, TypeError):
        raise refused() from None


def config(app_id):
    """The app's checked remediation block; None when the app has none. Any other repo is refused."""
    app = next((a for a in portfolio.load()["apps"] if a["id"] == app_id), None)
    block = app.get("remediation") if app else None
    link = (app or {}).get("same_app_as")
    if not block and link:  # an OpenShift app linked to a lab app inherits its remediation block; the retest runs on the fixed lab copy
        lab = next((a for a in portfolio.load()["apps"] if a["id"] == link), None) or {}
        block = dict(lab.get("remediation") or {}, lab_container=lab.get("lab_container"), retest_note="retest on fixed lab copy (same app)") if lab.get("remediation") else None
    if not block:
        return None
    rules, repo = policy(), str(block.get("repo", ""))
    match = REPO.fullmatch(repo)
    path = str(block.get("path", ""))
    if (not all(k in block for k in REQUIRED) or not match or match.group(1).lower() not in rules["allowed_owners"]
            or match.group(1).lower() in rules["denied_owners"] or not SAFE.fullmatch(str(block["base"]))
            or path.startswith("/") or ".." in path.split("/") or not isinstance(block["fixed_port"], int)):
        raise refused()
    return dict(block)


def scope(task, payload):
    """What is approved: this repo, this path, this fixed lab, these confirmed findings with their recipes."""
    cfg = config(task.get("app"))
    finds = (payload or {}).get("findings")
    if cfg is None or not isinstance(finds, list) or not finds or len(finds) > 12:
        raise refused()
    return {"schema_version": 1, "tool": TOOL, "run_id": f"csbc-{TOOL}-{task['id']}", "repo": cfg["repo"],
            "base": cfg["base"], "path": cfg["path"], "fixed_lab": cfg["fixed_lab"], "findings": finds,
            "max_patch_lines": policy()["max_patch_lines"]}
