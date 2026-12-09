"""Apps that are the same application share what is learned about them (routes, assets)."""

from . import portfolio


def of(app_id):
    """The app id whose learned routes and assets `app_id` uses: its `same_app_as` in the portfolio
    (e.g. an OpenShift copy of a lab app), or itself."""
    app = next((a for a in portfolio.load()["apps"] if a.get("id") == app_id), None)
    return (app or {}).get("same_app_as") or app_id
