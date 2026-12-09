"""DEV-only settings kept in settings.json beside the data dir. A new setting is one new DEFAULTS entry."""

import json
import threading

from .contracts import RuntimeFault

DEFAULTS = {"task_credit_cap": {"default": 500, "min": 50, "max": 2000}}


class DevSettings:
    def __init__(self, store):
        self.path = store.root.parent / "settings.json"
        self.lock = threading.Lock()

    def _stored(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except ValueError as error:
            raise RuntimeFault(f"settings.json is not valid JSON: {error}") from error
        if not isinstance(data, dict):
            raise RuntimeFault("settings.json must hold a JSON object.")
        return data

    def all(self):
        stored = self._stored()
        return {key: stored.get(key, spec["default"]) for key, spec in DEFAULTS.items()}

    def write(self, key, value):
        spec = DEFAULTS.get(key)
        if spec is None:
            raise RuntimeFault(f"Unknown setting: {key}.")
        if type(value) is not int or not spec["min"] <= value <= spec["max"]:
            raise RuntimeFault(f"{key} must be an integer from {spec['min']} to {spec['max']}.")
        with self.lock:
            stored = self._stored()
            stored[key] = value
            temp = self.path.with_suffix(".tmp")
            temp.write_text(json.dumps(stored, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            temp.replace(self.path)
        return self.all()
