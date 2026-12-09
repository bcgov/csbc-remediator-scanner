"""DEV-only parser promotion: the first successful live run validates a fixture-validated parser.

Only the checkout directory named `dev` is DEV. test and main keep requiring live_validated.
The promotion list lives in ops/runtime/parser-live.json (one JSON list of tool ids).
"""

from __future__ import annotations

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROMOTED = ROOT / "ops" / "runtime" / "parser-live.json"
DEV_ENV = "CSBC_PARSER_DEV"  # passed to the Rust gate, which has no other way to know


def is_dev():
    return ROOT.name == "dev"


def promoted(path=PROMOTED):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    return {item for item in data if isinstance(item, str)} if isinstance(data, list) else set()


def promote(tool_id, have, path=PROMOTED):
    """Record the first live run. Returns True only when this call promoted the parser."""
    if not is_dev() or have != "fixture_validated" or tool_id in promoted(path):
        return False
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(sorted(promoted(path) | {tool_id})) + "\n", encoding="utf-8")
    os.replace(temporary, path)
    return True
