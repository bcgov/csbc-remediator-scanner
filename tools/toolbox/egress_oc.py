"""The oc_tunnel flavour of the lab egress: a passive scan of one OpenShift app through the owner's
local `oc port-forward`. The run uses ONE persistent internal docker network (OC_NET), made by the
owner, never created or removed here. The tool container reaches the tunnel only through the
gateway IP and gets no route out. See egress.py for the lab flavour."""

import json

from .egress import INSPECT_CAP, lab_host_name
from .egress_owned import data_class_error
from .errors import OC_TUNNEL, RunnerError

OC_NET = "csbc-oc-tunnel"
OC_SUBNET = "172.31.250.0/29"
OC_GATEWAY = "172.31.250.1"


def valid_oc_tunnel(name):
    return isinstance(name, str) and OC_TUNNEL.fullmatch(name) is not None


def oc_host(oc_tunnel):
    return f"{oc_tunnel}.test"


def require_oc_tunnel(tool, scope, oc_tunnel):
    """Raise RunnerError unless an oc_tunnel run is allowed. Pure: no process."""
    if not valid_oc_tunnel(oc_tunnel):
        raise RunnerError("oc_tunnel: the app name is invalid")
    if not getattr(tool, "oc_tunnel", False) or tool.egress_mode not in ("internal", "internal_lab"):
        raise RunnerError("oc_tunnel: this tool is not allowed through the OC tunnel (passive tools only)")
    if scope.placeholder:
        raise RunnerError("oc_tunnel: a real owner approval is required")
    problem = data_class_error(scope)
    if problem:
        raise RunnerError(problem)
    host = scope.host if scope.url is None else scope.url["host"]
    if not lab_host_name(host) or host != oc_host(oc_tunnel):
        raise RunnerError("oc_tunnel: the approved host must be oc-<app>.test of the named app")
    if scope.oc_tunnel != oc_tunnel or scope.lab_container is not None:
        raise RunnerError("oc_tunnel: the approval oc_tunnel differs from the run app")
    return host


def oc_inspect_argv():
    return ("docker", "network", "inspect", OC_NET)


def check_oc_network(network_result, *, tool_container, tool_attached):
    """Fail closed unless the tunnel network is the exact owner-made one: internal, the fixed
    subnet, and holding only the tool container (when attached) and nothing else."""
    if getattr(network_result, "returncode", None) != 0:
        raise RunnerError("oc_tunnel: the network could not be inspected; refused")
    data = bytes(getattr(network_result, "stdout", b""))
    try:
        doc = json.loads(data.decode("utf-8")) if 0 < len(data) <= INSPECT_CAP else None
    except (ValueError, RecursionError):
        doc = None
    if not isinstance(doc, list) or len(doc) != 1 or not isinstance(doc[0], dict):
        raise RunnerError("oc_tunnel: the network inspect output is unusable; refused")
    net = doc[0]
    configs = (net.get("IPAM") or {}).get("Config") if isinstance(net.get("IPAM"), dict) else None
    subnets = [c.get("Subnet") for c in configs if isinstance(c, dict)] if isinstance(configs, list) else None
    if net.get("Name") != OC_NET or net.get("Internal") is not True or subnets != [OC_SUBNET]:
        raise RunnerError("oc_tunnel: the network is not the internal csbc-oc-tunnel network; refused")
    members = net.get("Containers") or {}
    if not isinstance(members, dict) or any(not isinstance(m, dict) for m in members.values()):
        raise RunnerError("oc_tunnel: the network member list has an unexpected shape")
    names = sorted(m.get("Name") for m in members.values())
    if names != ([tool_container] if tool_attached else []):
        raise RunnerError("oc_tunnel: the network holds other containers; refused")
    return True


def verify_oc_network(runner, plan, *, tool_attached=False):
    try:
        result = runner(list(plan.oc_inspect_argv), 30, INSPECT_CAP)
    except Exception:
        raise RunnerError("oc_tunnel: an inspect call failed; refused") from None
    return check_oc_network(result, tool_container=plan.container_name, tool_attached=tool_attached)
