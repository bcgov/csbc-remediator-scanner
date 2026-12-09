"""Dev shortcut: launch a portfolio app with the Copilot planner under the owner's name.

Usage: python3 dev_tools/launch_app.py "http://127.0.0.1:PORT/#token=..." [--app example-api] [--name "Repository maintainer"]
The link is the one the engine prints at start (or env CSBC_LINK). Same route as the screen:
pre-approvals, layer doors and the Rust gate all still apply. Running this IS your disclosure and
your consent to send the goal and graph to GitHub Copilot."""

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

DONE = {"completed", "cancelled", "blocked", "failed", "interrupted"}
POLL_SECONDS = 5
TIMEOUT_SECONDS = 15 * 60


def call(base, token, path, body=None):
    request = urllib.request.Request(base + path, headers={"Authorization": "Bearer " + token, "Origin": base},
                                     data=None if body is None else json.dumps(body).encode(),
                                     method="GET" if body is None else "POST")
    with urllib.request.urlopen(request, timeout=30) as reply:
        return json.load(reply)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("link", nargs="?", default=os.environ.get("CSBC_LINK"))
    parser.add_argument("--app", default="example-api")
    parser.add_argument("--name", default="Repository maintainer")
    args = parser.parse_args()
    if not args.link or "#token=" not in args.link:
        sys.exit("Give the engine link with #token=... (or set CSBC_LINK).")
    parts = urlsplit(args.link)
    base, token = f"{parts.scheme}://{parts.netloc}", parts.fragment.split("token=", 1)[1]
    try:
        task = call(base, token, "/api/tasks", {"app_id": args.app, "planner": "copilot",
                    "executor_name": args.name, "disclosure_accepted": True, "consent_copilot": True})
        task_id = task["id"]
        print("task", task_id)
        seen = 0
        deadline = time.monotonic() + TIMEOUT_SECONDS
        while time.monotonic() < deadline:
            detail = call(base, token, "/api/tasks/" + task_id)
            notes = detail.get("approval_notes", [])
            for note in notes[seen:]:
                print("  *", str(note)[:160])
            seen = len(notes)
            info = detail.get("task", {})
            if info.get("status") in DONE:
                print("status :", info.get("status"))
                print("verdict:", info.get("verdict"))
                print("error  :", info.get("error"))
                print("task id:", task_id)
                return
            time.sleep(POLL_SECONDS)
        sys.exit(f"Timed out after 15 minutes; task {task_id} may still be running. Check the screen.")
    except urllib.error.HTTPError as err:
        raw = err.read().decode(errors="replace")
        try:
            message = json.loads(raw)
        except ValueError:
            message = raw
        sys.exit(f"Engine returned HTTP {err.code}: {message}")
    except urllib.error.URLError as err:
        sys.exit(f"Cannot reach the engine: {err.reason}")


if __name__ == "__main__":
    main()
