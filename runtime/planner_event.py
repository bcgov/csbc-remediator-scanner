"""One 'planner_run' task event per planning round: the record that the kernel really ran the planner.
Facts are measured here (planner, model when known, model calls, seconds, exit); a missing fact stays None."""
import json
import os
import re
import time

from . import agent_models, model_worker

RAW_MAX = 2000  # chars of the raw planner reply kept on an invalid decision (csbc-cnh.7.14)
_SECRET = re.compile(r"(?i)(bearer\s+|basic\s+|(?:password|passwd|secret|token|api[_-]?key)[\"']?\s*[:=]\s*[\"']?)"
                     r"[^\s\"',}]+|eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9._-]+|\b[A-Za-z0-9+_-]{40,}={0,2}")


def redacted(text):
    """The raw reply cut to RAW_MAX chars; anything that looks like a token or password is replaced."""
    return _SECRET.sub(lambda m: (m.group(1) or "") + "[redacted]", str(text)[:RAW_MAX])


def run(store, task_id, name, planner, decide):
    """Call decide(); record the run even when it fails. exit is 0 or the fault code."""
    del model_worker.USED[:]
    calls, last, ask, started, code = [0], [None], getattr(planner, "ask", None), time.monotonic(), 0
    if ask is not None:
        def counted(prompt):
            calls[0] += 1
            last[0] = ask(prompt)
            return last[0]
        planner.ask = counted
    try:
        return decide()
    except Exception as error:
        code = getattr(error, "code", type(error).__name__)
        raise
    finally:
        if ask is not None:
            del planner.ask
        model = agent_models.selected(name) if name in ("copilot", "local") else None
        real = list(model_worker.USED)  # what the CLI answered with; 'model' keeps the selected value when none was reported
        facts = {"planner": name, "model": model, "models": real or None, "calls": calls[0], "seconds": round(time.monotonic() - started, 1), "exit": code}
        if code == "invalid_agent_decision" and last[0] is not None:
            facts["raw"] = redacted(last[0])  # the refused reply, so the cause can be read later
        store.record_event(task_id, "planner_run", json.dumps(facts, sort_keys=True))
