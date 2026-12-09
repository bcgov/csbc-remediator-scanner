"""DEV standing accept for oc_tunnel apps: approved exactly like the lab (audit detail marks the tunnel)."""

from . import oc_app
from .contracts import RuntimeFault

DETAIL = "oc_tunnel"


def is_oc_app(store, task_id):
    try:
        return oc_app.for_task(store.task(task_id)) is not None
    except RuntimeFault:
        return False
