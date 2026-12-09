"""Portfolio apps reached through the owner's local `oc port-forward` (mode oc_tunnel): in DEV they behave
like the lab; only the path differs, the internal csbc-oc-tunnel docker network (tools/toolbox/egress_oc.py)."""

import re

MODE = "oc_tunnel"
NAMESPACES = ("ns-example-dev",)
_ID = re.compile(r"^oc-[a-z0-9-]{1,40}$")
_NAME = re.compile(r"^[a-z0-9][a-z0-9.-]{0,62}$")


def well_formed(item):
    """A scannable oc_tunnel app: its own tunnel entry, an allowed namespace, no lab container."""
    tunnel = item.get("oc_tunnel")
    return (item.get("mode") == MODE and bool(item.get("data_class"))
            and not item.get("lab_container") and _ID.fullmatch(str(item.get("id"))) is not None
            and isinstance(tunnel, dict) and tunnel.get("namespace") in NAMESPACES
            and isinstance(tunnel.get("service"), str) and _NAME.fullmatch(tunnel["service"]) is not None
            and type(tunnel.get("local_port")) is int and 1024 <= tunnel["local_port"] <= 65535)


def for_task(task):
    """The portfolio entry of an oc_tunnel app this task scans, or None for a lab/owned_local task."""
    from . import portfolio  # deferred: portfolio imports this module
    app = next((a for a in portfolio.load()["apps"] if a.get("id") == (task or {}).get("app")), None)
    return app if app and app.get("scannable") and app.get("mode") == MODE else None


def endpoint(task, ref, lab_host, lab_port, mode=None):
    """(host, port, scope identity fields) a scan approves: the lab target, or oc-<app>.test on the tunnel port."""
    app = for_task(task)
    if app is None:
        return lab_host, lab_port, {"lab_container": ref}
    return f"{app['id']}.test", app["oc_tunnel"]["local_port"], {"oc_tunnel": app["id"]}


def lab_ports(task, ports, port):
    """The lab ports a scan covers, with the lab port moved to the tunnel port for an oc_tunnel app."""
    from .capability_base import LAB_PORT
    return [port if p == LAB_PORT else p for p in ports] if ports and for_task(task) else ports
