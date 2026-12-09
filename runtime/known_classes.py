"""Finding classes this app already confirmed in earlier scans (knowledge/apps/<app>/discovered) that no
verify_candidate of this task covers yet. A hint for the planner's re-ask; the agent still decides."""

import json
from pathlib import Path

from . import app_knowledge
from .signal_coverage import _nodes, _tokens

ROOT = Path(__file__).resolve().parents[1] / "knowledge" / "apps"


def uncovered(graph, app):
    folder = ROOT / app_knowledge.of(app) / "discovered"
    covered = [_tokens(json.dumps((n.get("payload") or {}).get("recipe") or {})
                       + str(((n.get("payload") or {}).get("tags") or {}).get("vulnclass", "")))
               for n in _nodes(graph, "intent") if n["tool"] == "verify_candidate"]
    stems = sorted(p.stem for p in folder.glob("*.md")) if folder.is_dir() else []
    return [s for s in stems if not any(_tokens(s) & t for t in covered)]
