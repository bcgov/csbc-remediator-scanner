"""The scope a `custom_path` pre-approval pins: what the agent may do on its own path when no catalog
tool fits. Nothing here runs anything; it only builds the exact envelope a person approves, so the
existing exact-match pre-approval check (store_preapproval.find_match) enforces every limit.
Own scripts are read-only, boxed, and limited to the pinned target. Test/synthetic data only for now."""

from .capability_base import LAB_HOST, VERIFY_NETWORK
from .contracts import RuntimeFault
from .method_catalog import SAFE, http_methods

CUSTOM_TOOL = "custom_path"
ALLOWED_DATA_CLASSES = ("synthetic",)  # real human data gets no own scripts until the owner decides otherwise
LIMITS = {"max_steps": 6, "max_requests": 20, "wall_seconds": 120, "memory_mb": 128, "pids": 64,
          "max_output_bytes": 16384, "max_runs_per_grant": 5}


def _methods_for(app):
    """The catalog methods, the ceiling for every app. The app record may still name its own extras."""
    catalog = http_methods()
    extra = app.get("write_methods") or []
    if not isinstance(extra, (list, tuple)) or any(m in SAFE or m not in catalog for m in extra):
        raise RuntimeFault("Own paths may only add state-changing methods from the catalog.", "custom_path_methods")
    return catalog


def scope_for_custom_path(app):
    """The pinned scope for this portfolio app, or a RuntimeFault when its data class is not allowed."""
    oc = app.get("mode") == "oc_tunnel"  # DEV: an OpenShift app behaves like the lab; only its network path differs
    if not oc and app.get("data_class") not in ALLOWED_DATA_CLASSES:
        raise RuntimeFault("Own paths are only allowed on apps with test or synthetic data.", "custom_path_data_class")
    methods = _methods_for(app)
    scope = {"app": app["id"], "lab_container": app.get("lab_container") or app["id"],
             "pinned_host": f"{app['id']}.test" if oc else LAB_HOST, "network": "csbc-oc-tunnel" if oc else VERIFY_NETWORK, "methods": methods, "data_class": app["data_class"],
             "limits": dict(LIMITS), "images": "pinned-digest-only", "report": "every-step"}
    if not set(methods) <= SAFE:
        scope["effect"] = "This check may change data in the app."
    return scope
