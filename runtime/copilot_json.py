"""Reads `copilot --output-format json` (one JSON event per line): the reply text and the model that really answered."""
import json


def parse(output):
    """(text, model): text of every assistant.message, model of the last one. model is None when not reported."""
    texts, model = [], None
    for line in output.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        data = event.get("data") if isinstance(event, dict) else None
        if isinstance(event, dict) and event.get("type") == "assistant.message" and isinstance(data, dict):
            texts.append(str(data.get("content") or ""))
            model = data.get("model") or model
    return "\n".join(texts), model
