"""Candidate routes = portfolio routes + the paths the app's code registers (context/probes/code-paths.tsv, via the layer door)."""

from tools import layer_proxy
from . import app_context, portfolio

CODE_PATHS = "probes/code-paths.tsv"
LIMIT = 60


def code_paths(app_id):
    """Literal paths from the context file; [] when absent or the door does not allow it."""
    app = app_context.app_knowledge.of(app_id)
    if not isinstance(app, str) or not app_context.APP_ID.fullmatch(app):
        return []
    path = layer_proxy.ROOT / "knowledge" / "apps" / app / "context" / CODE_PATHS
    if not path.is_file() or layer_proxy.check("knowledge", path.relative_to(layer_proxy.ROOT).as_posix())["verdict"] != "allow":
        return []
    rows = (line.split("\t") for line in path.read_text(encoding="utf-8", errors="replace").splitlines() if line.startswith("/"))
    return [{"path": r[0], "note": f"registered in code: {r[1][:50]}" if len(r) > 1 else "registered in code"} for r in rows if len(r[0]) <= 200]


def candidate(app_id, limit=LIMIT, portfolio=portfolio):
    """Portfolio routes first, then code paths not already listed; bounded by limit."""
    out = portfolio.candidate_routes(app_context.app_knowledge.of(app_id), limit=limit)
    have = {r["path"] for r in out}
    out += [r for r in code_paths(app_id) if r["path"] not in have]
    return out[:limit]
