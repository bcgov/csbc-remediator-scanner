"""Authorize all's second loop: a `custom_path` grant (the agent's own path) for every scannable app.

Same writer (admin_preapprovals.create), same audit line as the first loop; apps whose data class does
not allow own paths are listed as skipped, never forced."""

from . import admin_preapprovals, portfolio
from .custom_path_scope import CUSTOM_TOOL
from .store_preapproval import find_match


def grant_custom_paths(base, path, now, days, faults):
    created, skipped = [], []
    for app in (a for a in portfolio.load()["apps"] if a.get("scannable")):
        try:
            if find_match(CUSTOM_TOOL, admin_preapprovals.scope_for(CUSTOM_TOOL, app), now, path):
                continue
            request = {**base, "tool": CUSTOM_TOOL, "app_id": app["id"], "valid_days": days}
            created.append(admin_preapprovals.create(request, path)["id"])
        except faults as error:
            skipped.append(f"{CUSTOM_TOOL} for {app['id']}: {error}")
    return created, skipped
