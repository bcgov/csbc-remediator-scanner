"""Task reports: one daemon worker writes them, the API reads them. Never touches task state."""
import json
import logging
import shutil
import sqlite3
import threading
from datetime import datetime, timezone
from urllib.parse import quote

from tools import task_report, task_report_html

from . import remediation_stage, report_evidence, report_models, task_diagram

from .contracts import TERMINAL, identifier

LOG = logging.getLogger("csbc.reports")


def reports_dir(store):
    """Next to the data directory: ops/runtime gives ops/reports; a temporary run stays out of the repo."""
    return store.root.parent / "reports"


def _state(folder):
    for name, state in (("report.json", "ready"), ("report.failed", "failed")):
        if (folder / name).is_file() and not (folder / name).is_symlink():
            return state
    return "missing"


class ReportWorker:
    def __init__(self, root):
        self.db, self.out, self.wake, self.skipped = str(root / "runtime.sqlite3"), root.parent / "reports", threading.Event(), set()  # skipped: report folder not creatable, logged once

    def start(self):
        threading.Thread(target=self._loop, name="csbc-reports", daemon=True).start()

    def _loop(self):
        while True:
            try:
                self._sweep()
            except Exception:  # a report problem must never reach the engine
                LOG.exception("report sweep failed")
            self.wake.wait(5.0)
            self.wake.clear()

    def _sweep(self):
        db = sqlite3.connect("file:" + quote(self.db.replace("\\", "/")) + "?mode=ro", uri=True)
        try:
            ids = [row[0] for row in db.execute(f"SELECT id FROM tasks WHERE status IN ({','.join('?' * len(TERMINAL))})", tuple(TERMINAL))]
        finally:
            db.close()
        for task_id in ids:
            if task_id not in self.skipped and _state(self.out / task_id) == "missing":
                self._one(task_id, self.out / task_id)

    def _one(self, task_id, folder):
        tmp = self.out / (".tmp-" + task_id)
        try:
            shutil.rmtree(tmp, ignore_errors=True)
            shutil.rmtree(folder, ignore_errors=True)
            task_report.generate(self.db, task_id, str(tmp))
            report_evidence.mark_standing_accept(self.db, task_id, tmp)
            tmp.rename(folder)
            remediation_stage.write_file(self.db, task_id, folder)
            report_models.append(self.db, task_id, folder)
            task_diagram.save(self.db, task_id, folder)
            report_evidence.mirror(folder, task_id)
        except Exception as error:
            shutil.rmtree(tmp, ignore_errors=True)
            try:
                folder.mkdir(mode=0o700, parents=True, exist_ok=True)
                (folder / "report.failed").write_text(" ".join(f"{type(error).__name__}: {error}".split())[:200] + "\n", encoding="utf-8")
            except OSError:
                self.skipped.add(task_id)
                LOG.exception("report failure marker not written")


def _day(task):
    try:
        return datetime.fromtimestamp(float(task["created_at"]), timezone.utc).strftime("%Y-%m-%d")
    except (TypeError, ValueError, OverflowError, OSError):
        return "not recorded"


def listing(store):
    return [{"task_id": task["id"], "app": task["app"], "date": _day(task), "status": task["status"],
             "verdict": task["verdict"], "state": _state(reports_dir(store) / task["id"])}
            for task in store.tasks() if task["status"] in TERMINAL]


def read(store, task_id, dev):
    identifier(task_id)  # hex only, then confirmed by the store, then the path must stay inside
    store.task(task_id)
    base = reports_dir(store).resolve()
    folder = base / task_id
    state = _state(folder) if folder.resolve().parent == base else "missing"
    if state != "ready":
        error = (folder / "report.failed").read_text(encoding="utf-8").strip() if state == "failed" else None
        return {"task_id": task_id, "state": state, **({"error": error} if error else {})}
    try:
        report = json.loads((folder / "report.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"task_id": task_id, "state": "failed", "error": "report.json could not be read"}
    if not dev:
        report.pop("lab_container", None)
    md = folder / "report.md"
    markdown = md.read_text(encoding="utf-8") if md.resolve().parent == base / task_id and md.exists() else None
    return {"task_id": task_id, "state": "ready", "report": report, "html": task_report_html.render_html(report),
            **({"markdown": markdown} if markdown else {})}
