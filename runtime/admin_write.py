"""Writes made from the admin web. Each one needs a typed name and a ticked confirmation, is
checked against fixed lists, and leaves a line in the admin audit log. The server builds every
scope and path itself; the browser only names a choice."""

import json
import os
import tempfile
import threading
import time
from pathlib import Path

from tools import accept_layer_versions, layer_proxy
from . import admin_data, admin_images
from .contracts import RuntimeFault
from .store_preapproval import APPROVER_NAME

AUDIT_LOG = layer_proxy.ROOT / "ops" / "runtime" / "admin-audit.jsonl"
WRITE_LOCK = threading.Lock()  # one admin write at a time
NAME_RULE = "Your name must be 1 to 64 letters, digits, spaces or @ _ . -"


def actor(data):
    """The typed name, once the confirmation box is ticked."""
    name = data.get("name")
    if data.get("confirm") is not True:
        raise RuntimeFault("Tick the confirmation box first.", "confirm_required")
    if not isinstance(name, str) or not APPROVER_NAME.fullmatch(name.strip()):
        raise RuntimeFault(NAME_RULE, "invalid_request")
    return name.strip()


def audit(action, name, details, path=AUDIT_LOG):
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps({"ts": time.time(), "action": action, "name": name, "details": details}) + "\n")


def write_json_atomic(path, value):
    path = Path(path)
    descriptor, temporary = tempfile.mkstemp(prefix=".admin-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(value, indent=2) + "\n")
        os.replace(temporary, path)
    except BaseException:
        os.unlink(temporary)
        raise


def accept_versions(data, manifest=layer_proxy.MANIFEST, audit_log=AUDIT_LOG):
    name, layer, path = actor(data), data.get("layer"), data.get("path")
    if layer not in admin_data.DOOR_LAYERS:
        raise RuntimeFault("Pick identity, workflow, knowledge, capabilities or governance.", "invalid_request")
    allowed = [p for p, _ in admin_data.layer_files(layer) if (admin_data.ROOT / p).is_file()]
    if path is not None and path not in allowed:
        raise RuntimeFault("That file is not part of this layer.", "invalid_request")
    chosen = [(layer, path)] if path else [(layer, p) for p in allowed]
    from .dev_lab_auto import AUTO_NAME_STANDING
    with WRITE_LOCK:
        if name != AUTO_NAME_STANDING:  # image records are accepted by a person only
            admin_images.accept_records([p for _, p in chosen], name)
        count = accept_layer_versions.accept(manifest, name, chosen, root=admin_data.ROOT, only=set(chosen))
        audit("accept_versions", name, {"layer": layer, "files": [p for _, p in chosen]}, audit_log)
    return {"accepted": count}
