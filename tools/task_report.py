"""Write report.md and report.json for one finished runtime task, filled only from the DB."""
import argparse
from datetime import datetime, timezone
import json
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # works under python3 -I
import task_report_findings  # noqa: E402
import task_report_md  # noqa: E402
from task_report_render import clean, render  # noqa: E402

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # tools/ sits at the repo root


def read_rows(db_path, task_id):
    if not os.path.isfile(db_path):
        raise OSError(f"database not found: {db_path}")
    uri = "file:" + db_path.replace("\\", "/") + "?mode=ro"
    db = sqlite3.connect(uri, uri=True)
    try:
        db.row_factory = sqlite3.Row
        query = lambda sql: [dict(r) for r in db.execute(sql, (task_id,)).fetchall()]
        tasks = query("SELECT * FROM tasks WHERE id = ?")
        if not tasks:
            raise OSError(f"task not found: {task_id}")
        return (tasks[0], query("SELECT * FROM nodes WHERE task_id = ? ORDER BY rowid"),
                query("SELECT * FROM events WHERE task_id = ? ORDER BY sequence"),
                query("SELECT * FROM evidence WHERE task_id = ? ORDER BY id"))
    finally:
        db.close()


def _json(text):
    try:
        value = json.loads(text)
    except (TypeError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def parse(task, nodes, evidence):
    try:
        stamp = datetime.fromtimestamp(float(task["created_at"] or task["started_at"]), timezone.utc)
        task["day"] = stamp.strftime("%Y-%m-%d")
    except (TypeError, ValueError, OverflowError, OSError):
        task["day"] = task_report_md.NR
    task["target_obj"] = _json(task["target"])
    for node in nodes:
        node["data"] = _json(node["payload"])
    for row in evidence:
        row["doc"] = _json(row["body"])
        row["inner"] = _json(row["doc"].get("evidence"))  # a JSON string nested in the body


def _write(path, text):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.chmod(path, 0o600)  # also tightens a file that already existed
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(text)


def generate(db_path, task_id, out):
    """Write report.md and report.json under out; return both paths. Raises OSError, sqlite3.Error, ValueError."""
    task, nodes, events, evidence = read_rows(db_path, task_id)
    parse(task, nodes, evidence)
    report = clean(task_report_md.analyze(task, nodes, events, evidence))
    os.makedirs(out, mode=0o700, exist_ok=True)
    paths = [os.path.join(out, "report.md"), os.path.join(out, "report.json")]
    _write(paths[0], render(report))
    _write(paths[1], json.dumps(report, indent=2, sort_keys=True))
    task_report_findings.write_files(report, out, REPO_ROOT, clean)  # link targets for the report
    return paths


def main(argv=None):
    parser = argparse.ArgumentParser(description="Write a run report for one runtime task.")
    parser.add_argument("task_id")
    parser.add_argument("--db", default="ops/runtime/runtime.sqlite3")
    parser.add_argument("--out")
    args = parser.parse_args(argv)
    out = args.out or os.path.join("ops", "reports", args.task_id)
    try:
        paths = generate(args.db, args.task_id, out)
    except (OSError, sqlite3.Error, ValueError) as error:
        print(f"task_report: {' '.join(str(error).split())}", file=sys.stderr)
        return 2
    print("\n".join(paths))
    return 0


if __name__ == "__main__":
    sys.exit(main())
