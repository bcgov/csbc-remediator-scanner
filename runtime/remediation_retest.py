"""Retest of the FIX stage: build the fixed lab copy from the patched source, then Garage 2.0 re-verifies
each confirmed hypothesis against it with the same recipe (only the lab container is swapped)."""

import json
import shutil
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import app_knowledge, garage2_run, garage2_scope
from .contracts import RuntimeFault
from .remediation_pr import _run

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "ops" / "runtime" / "fixed-src"


def start_lab(cfg, patched_dir, task):
    """Keep the patched source, then (re)create the fixed lab copy on top of the existing compose project."""
    folder = ROOT / cfg["compose"]
    target = SRC / cfg["fixed_lab"]
    shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True)  # the repo holds only part of the app: start from the live lab source, then the patch on top
    _run(["docker", "cp", (cfg.get("lab_container") or task["target"]["lab_container"]) + ":/code/src/example_api/.", str(target)])
    shutil.copytree(patched_dir, target, ignore=shutil.ignore_patterns("__pycache__"), dirs_exist_ok=True)
    _run(["docker", "compose", "-p", cfg["fixed_lab"], "-f", str(folder / "docker-compose.yml"),
          "-f", str(folder / "docker-compose.patched.yml"), "up", "-d", "--force-recreate"], timeout=180, extra_env={"FIXED_SRC": str(target)})
    try:
        _run(["docker", "network", "connect", "csbc-verify-net", cfg["fixed_container"]])
    except RuntimeFault:
        pass  # already connected
    for _ in range(45):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{cfg['fixed_port']}/api/v2/meta/info", timeout=3)
            return
        except urllib.error.HTTPError:
            return  # the app answered
        except OSError:
            time.sleep(2)
    raise RuntimeFault("The fixed lab copy did not start.", "remediation_failed")


def retest(task, scope, approval, cfg):
    """{finding id: {recipe, retest: fixed|still open, garage, refuted}} from Garage 2.0 on the fixed lab."""
    out = {}
    for f in scope["findings"]:
        probe = dict(task, app=app_knowledge.of(task["app"]), target={"lab_container": cfg["fixed_container"]})  # lab app, not the OC one
        try:
            sc = garage2_scope.build(probe, {"recipe": f["recipe"], "tags": f["tags"]})
            result = garage2_run._verify_execute_v2(dict(probe, approval=dict(approval, scope=sc)))
            garage = json.loads(result["evidence"])["garage"]
            refuted = [r for r in garage.get("refutations") or [] if r.get("outcome") == "refuted"]
            status, reason = result["verdict"], garage.get("reason")
            out[f["id"]] = {"recipe": f["ref"], "retest": "fixed" if status == "not_reproduced" else "still open",
                            "garage": f"{status} ({reason})", "refuted": f"{len(refuted)}/{len(garage.get('refutations') or [])}"}
        except RuntimeFault as error:
            out[f["id"]] = {"recipe": f["ref"], "retest": "still open", "garage": f"not retested ({error.code})", "refuted": "0/0"}
    return out
