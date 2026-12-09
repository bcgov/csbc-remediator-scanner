"""Per-agent model choice (Copilot, Local/Spark), stored in config/agent-models.json. No model call here."""

import json
import os
import urllib.request
from pathlib import Path

from .contracts import RuntimeFault

CONFIG = Path(__file__).resolve().parent.parent / "config" / "agent-models.json"
MODELS_URL = (os.environ.get("CSBC_LLM_URL") or "http://127.0.0.1:18100/v1").strip().rstrip("/") + "/models"
AUTO = {"id": "auto", "label": "Auto (Copilot picks)", "provider": "auto"}
LABELS = {"copilot": "Copilot", "local": "Local models (Spark GPU)"}
CHECKS = {"copilot": "copilot_check.json", "local": "local_model_check.json"}


def _load():
    try:
        return json.loads(CONFIG.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"copilot": {"selected": "auto", "frontier": {}}, "local": {"selected": "", "last_known": []}}


def _live_local():
    try:
        with urllib.request.urlopen(MODELS_URL, timeout=2) as response:
            return [(m.get("id", ""), (m.get("status") or {}).get("value") or "unknown")
                    for m in json.load(response).get("data", []) if m.get("id")]
    except (OSError, ValueError, AttributeError):
        return []


def choices(agent, config=None):
    config = config or _load()
    if agent == "copilot":
        return [AUTO] + [{"id": i, "label": n, "provider": p} for p, rows in config["copilot"].get("frontier", {}).items() for i, n in rows]
    live = _live_local() or [(i, "unknown") for i in config["local"].get("last_known", [])]
    return [{"id": i, "label": i, "status": s} for i, s in live]


def selected(agent):
    return _load().get(agent, {}).get("selected") or ("auto" if agent == "copilot" else "")


def view():
    config = _load()
    return {a: {"selected": selected(a), "choices": choices(a, config)} for a in LABELS}


def select(data):
    """POST /api/dev/agent-models body -> view; RuntimeFault (400) for an unknown agent or model id."""
    from . import admin_write  # lazy: admin_write imports capabilities, which imports model_worker, which imports this

    name, agent, model = admin_write.actor(data), data.get("agent"), data.get("model")
    config = _load()
    if agent not in LABELS or model not in [c["id"] for c in choices(agent, config)]:
        raise RuntimeFault("agent must be copilot or local and model one of its choices.", "invalid_request")
    config[agent]["selected"] = model
    if agent == "local":
        config[agent]["last_known"] = [c["id"] for c in choices(agent, config)]
    admin_write.write_json_atomic(CONFIG, config)
    admin_write.audit("agent_model_select", name, {"agent": agent, "model": model})
    return view()


def agents(root):
    """The /api/options 'agents' list: planner, label, selected model, connected (last stored check)."""
    out = []
    for planner, label in LABELS.items():
        try:
            last = json.loads((Path(root) / "evidence" / CHECKS[planner]).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            last = {}
        out.append({"planner": planner, "label": label, "model": selected(planner),
                    "connected": last.get("state") == "connected", "checked_at": last.get("checked_at", "")})
    return out
