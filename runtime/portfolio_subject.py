"""The verification subject (repository + issue) an app carries in config/portfolio.json.

It is owner configuration, not something the person launching a task picks, and it needs no
switch in the 99 DEV tab. A missing or malformed subject is None: nothing is verified against it."""

from . import dev_subject, portfolio
from .contracts import RuntimeFault


def subject_for(app_id, path=portfolio.PORTFOLIO_FILE):
    try:
        app = next((item for item in portfolio.load(path)["apps"] if item["id"] == app_id), None)
    except RuntimeFault:
        return None
    declared = app.get("subject") if app else None
    if not isinstance(declared, dict):
        return None
    return dev_subject.valid_subject(declared.get("repository"), declared.get("issue"))
