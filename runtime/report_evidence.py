"""Mirror a finished report.md into the canonical evidence directory. Best-effort only."""
import json
import logging
import os
import re
import shutil
import sqlite3
from urllib.parse import quote

LOG = logging.getLogger("csbc.reports")


def mark_standing_accept(db_path, task_id, folder):
    """One marker line in report.md when any approval for the task came from DEV standing accept."""
    try:
        con = sqlite3.connect("file:" + quote(str(db_path).replace("\\", "/")) + "?mode=ro", uri=True)
        try:
            used = con.execute("SELECT 1 FROM approvals WHERE task_id=? AND decided_by LIKE 'dev-standing-accept%'",
                               (task_id,)).fetchone()
        finally:
            con.close()
        if used:
            with open(folder / "report.md", "a", encoding="utf-8") as handle:
                handle.write("\n> DEV standing accept: approvals in this run were automatic (director order 2026-11-25), "
                             "not decided by the owner. Admin acceptance is still required.\n")
    except Exception:
        LOG.exception("standing-accept marker skipped")


def mirror(folder, task_id):
    """Copy the finished report.md to the evidence directory (CSBC_EVIDENCE_DIR, default
    ~/security-evidence), named <app>-<date>-<task8>.md. Never raises: a copy problem must not
    fail or re-mark the report."""
    try:
        dest = os.environ.get("CSBC_EVIDENCE_DIR") or os.path.expanduser("~/security-evidence")
        report = json.loads((folder / "report.json").read_text(encoding="utf-8"))
        app = re.sub(r"[^A-Za-z0-9._-]+", "-", str(report.get("app") or "app")).strip("-") or "app"
        date = re.sub(r"[^0-9-]+", "", str(report.get("date") or "")) or "nodate"
        os.makedirs(dest, mode=0o700, exist_ok=True)
        shutil.copyfile(folder / "report.md", os.path.join(dest, f"{app}-{date}-{task_id[:8]}.md"))
        src = folder / "discovered"  # the report's finding cards, so its relative links resolve from the mirror
        if src.is_dir():
            shutil.copytree(src, os.path.join(dest, "discovered"), dirs_exist_ok=True)
    except Exception:
        LOG.exception("evidence mirror skipped")
