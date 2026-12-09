"""Quick local check for the OpenShift source: how many of the tunnels (bin/projects/csbc_oc_tunnels.sh) are up?"""

import json
import socket
import time
from pathlib import Path

_PORTFOLIO = Path(__file__).resolve().parent.parent / "config" / "portfolio.json"


def _tunnel_ports():
    try:
        apps = json.loads(_PORTFOLIO.read_text()).get("apps", [])
    except (OSError, ValueError):
        apps = []
    ports = [a["oc_tunnel"]["local_port"] for a in apps if a.get("oc_tunnel")]
    return ports or [18080]


def _up(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            return True
    except OSError:
        return False


_CACHE = {}
_TTL = 4.0


def app_live(port):
    """Is this tunnel port answering? Cached a few seconds so the menu does not hammer the sockets."""
    now = time.monotonic()
    hit = _CACHE.get(port)
    if hit is None or now - hit[0] > _TTL:
        hit = _CACHE[port] = (now, _up(port))
    return hit[1]


def with_live(app, view):
    """Add 'live' to the public view of an oc_tunnel app; lab apps are returned unchanged."""
    return dict(view, live=app_live(app["oc_tunnel"]["local_port"])) if app.get("oc_tunnel") else view


def oc_status():
    ports = _tunnel_ports()
    up = sum(_up(p) for p in ports)
    return f"OC live {up}/{len(ports)}" if up else "OC offline"
