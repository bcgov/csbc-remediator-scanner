"""DEV live check of the Spark local model: ONE real chat call that must echo a random nonce."""

import json, secrets, time, urllib.error, urllib.request
from datetime import datetime, timezone
from pathlib import Path

from . import admin_write, agent_models, dev_spark_tunnel
from .contracts import RuntimeFault

ENDPOINT = dev_spark_tunnel.MODELS_URL.rsplit("/", 1)[0]
RESULT = Path("evidence") / "local_model_check.json"
EMPTY = {"state": "never_tested", "endpoint": ENDPOINT, "tunnel_up": False, "model": "", "nonce": "",
         "nonce_echoed": False, "latency_ms": 0, "http_status": None, "error": "", "checked_at": "",
         "checked_by": "", "evidence_path": str(RESULT)}


def last(root):
    try:
        return json.loads((Path(root) / RESULT).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return dict(EMPTY)


def _reachable():
    try:
        urllib.request.urlopen(dev_spark_tunnel.MODELS_URL, timeout=3).close()
    except urllib.error.HTTPError:
        return True
    except (OSError, ValueError):
        return False
    return True


def _chat(model, nonce):
    prompt = f"Reply with exactly this text and nothing else: CSBC-PING-{nonce}"
    body = json.dumps({"model": model, "max_tokens": 64, "temperature": 0,
                       "messages": [{"role": "user", "content": prompt}]}).encode()
    request = urllib.request.Request(ENDPOINT + "/chat/completions", body, {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            return response.status, response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8", "replace")


def check(root, name):
    out = dict(EMPTY, nonce=secrets.token_hex(6), checked_by=name,
               checked_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    start = time.monotonic()
    out["tunnel_up"] = _reachable()
    if not out["tunnel_up"]:
        out["state"] = "tunnel_down"
    else:
        out["model"] = agent_models.selected("local")
        if not out["model"]:
            out["state"] = "no_model_selected"
        else:
            try:
                out["http_status"], text = _chat(out["model"], out["nonce"])
                out["nonce_echoed"] = f"CSBC-PING-{out['nonce']}" in text
                out["state"] = "connected" if out["http_status"] == 200 and out["nonce_echoed"] else "error"
                if out["state"] == "error":
                    out["error"] = f"HTTP {out['http_status']}, nonce {'echoed' if out['nonce_echoed'] else 'not echoed'}"
            except (OSError, ValueError) as error:
                out.update(state="error", error=f"{type(error).__name__}: {error}"[:200])
    out["latency_ms"] = int((time.monotonic() - start) * 1000)
    (Path(root) / RESULT).parent.mkdir(parents=True, exist_ok=True)
    admin_write.write_json_atomic(Path(root) / RESULT, out)
    admin_write.audit("local_model_check", name, {"state": out["state"], "http_status": out["http_status"],
                                                  "latency_ms": out["latency_ms"]})
    return out


def handle(root, data):
    name = data.get("name")
    if not isinstance(name, str) or not admin_write.APPROVER_NAME.fullmatch(name.strip()):
        raise RuntimeFault(admin_write.NAME_RULE, "invalid_request")
    return check(root, name.strip())
