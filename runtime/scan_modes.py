"""Looking up one scan mode by name. With no mode named, the values are today's defaults."""

from .contracts import RuntimeFault
from .method_catalog import scan_modes

DEFAULTS = {
    "nmap_connect_scan": {"ports": None, "max_seconds": 120, "max_rate": 10, "max_output_bytes": 524288},
    "zap_baseline": {"profile": "baseline", "spider_minutes": 1, "max_seconds": 600,
                     "max_requests_total": 200, "max_output_bytes": 2097152},
    "zap_full_active": {"profile": "active", "spider_minutes": 5, "max_seconds": 900,
                        "max_requests_total": 300, "max_output_bytes": 4194304},
}
FAMILY = {"zap_baseline": ("zap_baseline", "zap_full_active")}  # the scan_zap capability runs either ZAP tool


def tools_of(tool):
    return FAMILY.get(tool, (tool,))


def mode_values(tool, name=None):
    """The bounded values for `tool`: the defaults, or the named catalog mode (refused when unknown
    or when it belongs to another tool). `ports` of None means the lab port."""
    values = dict(DEFAULTS.get(tool, {}))
    if name is None:
        if not values:
            raise RuntimeFault("This tool needs a scan mode from the catalog.", "invalid_agent_decision")
        return values
    mode = scan_modes().get(name) if isinstance(name, str) else None
    if mode is None or mode["tool"] not in tools_of(tool):
        raise RuntimeFault("The proposed scan mode is not in the catalog.", "invalid_agent_decision")
    values.update({key: value for key, value in mode.items() if key != "tool"})
    return values


def is_mode(name):
    return isinstance(name, str) and name in scan_modes()
