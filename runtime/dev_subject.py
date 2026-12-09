"""The verification subject (repository + issue) that Garage records are built for.

The values come from the environment (`CSBC_REPOSITORY`, `CSBC_ISSUE`). A switch, flipped in the
99 DEV tab and stored in a small file inside the engine's data directory, decides whether they may
be used at all. The switch starts OFF: with it off, or with a missing or invalid value, no
verification is prepared. The switch approves nothing; the human approval gate stays separate.
"""

import json
import os
import re
import tempfile
from pathlib import Path

REPOSITORY_ENV = "CSBC_REPOSITORY"
ISSUE_ENV = "CSBC_ISSUE"
SWITCH_FILE = "dev-subject.json"
_MAX_ISSUE = 2_147_483_647
_REPOSITORY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}$")  # same shape Garage accepts


def _from_environment():
    repository = os.environ.get(REPOSITORY_ENV, "").strip()
    raw_issue = os.environ.get(ISSUE_ENV, "").strip()
    issue = int(raw_issue) if raw_issue.isascii() and raw_issue.isdigit() else None
    if issue is not None and not 1 <= issue <= _MAX_ISSUE:
        issue = None
    return (repository if _REPOSITORY.fullmatch(repository) else None), issue


def valid_subject(repository, issue):
    """{"repository", "issue"} when both have the shape Garage accepts, else None."""
    if not isinstance(repository, str) or not _REPOSITORY.fullmatch(repository):
        return None
    if type(issue) is not int or not 1 <= issue <= _MAX_ISSUE:
        return None
    return {"repository": repository, "issue": issue}


def is_enabled(root):
    try:
        with open(Path(root) / SWITCH_FILE, encoding="utf-8") as handle:
            return json.load(handle).get("enabled") is True
    except (OSError, ValueError, AttributeError):
        return False


def set_enabled(root, enabled):
    """Atomic write through a fresh private temp file, so a planted symlink is never followed."""
    descriptor, temporary = tempfile.mkstemp(prefix=".dev-subject-", dir=root)  # 0600, O_EXCL
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump({"enabled": bool(enabled)}, handle)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, Path(root) / SWITCH_FILE)
    except BaseException:
        os.unlink(temporary)
        raise


def status(root):
    repository, issue = _from_environment()
    return {"enabled": is_enabled(root), "repository": repository, "issue": issue,
            "needs": [REPOSITORY_ENV, ISSUE_ENV]}


def current(root):
    """{"repository", "issue"} when the switch is on and both values are valid, else None."""
    state = status(root)
    if not state["enabled"] or state["repository"] is None or state["issue"] is None:
        return None
    return {"repository": state["repository"], "issue": state["issue"]}
