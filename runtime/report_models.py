"""Appends 'Models used' to report.md: one line per planner, model id and call count, from the planner_run events."""
import json
import logging
import sqlite3
from urllib.parse import quote

LOG = logging.getLogger(__name__)


def lines(db_path, task_id):
    db = sqlite3.connect("file:" + quote(str(db_path).replace("\\", "/")) + "?mode=ro", uri=True)
    try:
        rows = [r[0] for r in db.execute("SELECT message FROM events WHERE task_id=? AND kind='planner_run' ORDER BY sequence", (task_id,))]
    finally:
        db.close()
    totals = {}
    for message in rows:
        d = json.loads(message)
        for model, n in [(m, 1) for m in d.get("models") or []] or [(d.get("model") or "not reported", d.get("calls") or 0)]:
            totals[(d.get("planner"), model)] = totals.get((d.get("planner"), model), 0) + n
    provider = {"copilot": "GitHub Copilot", "local": "local"}
    return [f"- role: planner; provider: {provider.get(p, p)}; model: {m}; calls: {c}" for (p, m), c in sorted(totals.items(), key=str)]


def append(db_path, task_id, folder):
    """Never raises: the report must not depend on it."""
    try:
        found = lines(db_path, task_id)
        if found:
            with open(folder / "report.md", "a", encoding="utf-8") as out:
                out.write("\n## Models used\n\n" + "\n".join(found) + "\n")
    except Exception:
        LOG.exception("models section skipped")
