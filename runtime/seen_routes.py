"""The routes a scan actually saw: the only paths a Garage 2.0 recipe may use.

A scan fact looks like: "Toolbox run finished: ... Routes: /, /api/v2, /robots.txt Signals: ...".
Anything that is not an exact absolute path (no query, no scheme) is ignored."""

import re

from . import context_routes

_ROUTES = re.compile(r"Routes: (.*?)(?: Signals:|$)")
_PATH = re.compile(r"/[A-Za-z0-9._~/-]{0,200}")


def from_graph(graph):
    """The set of exact paths named by the scan facts of this task's graph."""
    seen = set()
    for node in graph.get("exploration", {}).get("nodes", ()):
        found = _ROUTES.search(node["label"]) if node.get("kind") == "fact" else None
        for token in (found.group(1).split(",") if found else ()):
            if _PATH.fullmatch(token.strip()):
                seen.add(token.strip())
    return seen


def approved(app_id):
    """Portfolio routes (scan_candidate_routes via same_app_as) a recipe may use when the scan saw none."""
    return {r["path"] for r in context_routes.candidate(app_id, limit=200) if _PATH.fullmatch(r["path"])}
