"""Garage 2.0 for an OpenShift app reached through the owner's oc tunnel (same methods as the lab).

The verifier container joins the internal csbc-oc-tunnel network with --add-host oc-<app>.test:<gateway>
and targets oc-<app>.test:<local_port>, like the toolbox oc_tunnel mode (tools/toolbox/egress_oc.py).
The tunnel already listens on that gateway port, so no recording proxy sits in front of it."""

import os
import subprocess
import uuid

from tools.toolbox.egress_oc import OC_GATEWAY, OC_NET, check_oc_network, oc_host, oc_inspect_argv
from tools.toolbox.errors import RunnerError

from . import oc_app
from .capability_base import VERIFIER_IMAGE, _DIGEST, _minimal_env
from .contracts import RuntimeFault

NAME = "csbc-garage2-oc-"


def app_for(task):
    return oc_app.for_task(task)


def revision():
    """The accepted verifier image digest (64 hex): the pinned 'revision' of an OC verification."""
    bad = RuntimeFault("The verifier image digest is unavailable.", "verify_unavailable")
    try:
        done = subprocess.run(["docker", "image", "inspect", VERIFIER_IMAGE, "--format", "{{.Id}}"], shell=False,
                              capture_output=True, text=True, timeout=10, env=_minimal_env())
    except (OSError, subprocess.SubprocessError):
        raise bad from None
    digest = done.stdout.strip().removeprefix("sha256:")
    if done.returncode != 0 or not _DIGEST.fullmatch(digest):
        raise bad
    return digest


def scope_fields(app, methods):
    """The scope parts that differ from a lab run (same methods as the lab)."""
    return {"target": {"url": f"http://{oc_host(app['id'])}:{app['oc_tunnel']['local_port']}"},
            "oc_tunnel": app["id"], "data_class": app["data_class"], "revision": revision()}


def check_network():
    """Fail closed unless csbc-oc-tunnel is the owner-made internal network with nobody on it."""
    try:
        done = subprocess.run(list(oc_inspect_argv()), shell=False, capture_output=True, timeout=30, env=_minimal_env())
        check_oc_network(done, tool_container="", tool_attached=False)
    except (OSError, subprocess.SubprocessError, RunnerError):
        raise RuntimeFault("The OC tunnel network is not the expected internal network.", "verify_unavailable") from None


def command(tmp, scope, methods, binary):
    """docker run for the verifier on the oc tunnel network (no recording proxy)."""
    host, port = oc_host(scope["oc_tunnel"]), scope["target"]["url"].rsplit(":", 1)[1]
    routes = ",".join(path.strip() for path in scope["route"].split(",") if path.strip())
    return [
        "docker", "run", "--rm", "--name", NAME + uuid.uuid4().hex[:8], "--read-only", "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges", "--pids-limit", "64", "--memory", "128m",
        "--tmpfs", "/tmp:rw,noexec,nosuid,size=16m", "--network", OC_NET, "--add-host", f"{host}:{OC_GATEWAY}",
        "--user", f"{os.getuid()}:{os.getgid()}", "--env", "GARAGE2_AUTH_HEADER",  # value set by garage2_run
        "--mount", f"type=bind,src={tmp}/in,dst=/input,readonly", "--mount", f"type=bind,src={tmp}/out,dst=/output",
        "--mount", f"type=bind,src={binary},dst=/garage2,readonly", "--entrypoint", "/garage2", VERIFIER_IMAGE,
        "verify", "--target-host", host, "--target-port", port, "--pinned-host", host,
        "--routes", routes, "--methods", methods,
        "--max-requests", str(scope["limits"]["max_requests"]), "--max-seconds", str(scope["limits"]["max_seconds"]),
        "--recipe", "/input/recipe.json", "--meta", "/input/meta.json", "--out", "/output"]
