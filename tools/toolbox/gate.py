"""Image acceptance gate.

A tool can run only when both are true:

1. its catalog entry has `image_digest` as `sha256:<64 hex>`, and
2. `knowledge/decisions/toolbox-image-<tool>.md` exists and its front matter
   holds the same digest, a non-empty `accepted_by` and `status: accepted`.

The template (`2026-11-19-toolbox-image-acceptance-template.md`) is never
accepted: it has `status: template` and its file name does not match.
"""

from __future__ import annotations

import os
from pathlib import Path
import re
import stat

from .catalog import Tool
from .dev_parser import is_dev, promoted
from .errors import DIGEST, NAME, GateError

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DECISIONS = ROOT / "knowledge" / "decisions"
MAX_RECORD_BYTES = 65_536
_KEY = re.compile(r"^([a-z_]{1,32}):[ \t]*(.*)$")
_PENDING = re.compile(r"(?i)^(?:|todo|tbd|pending|none|null|n/a|<.*>|\[.*\]|owner name|owner_name|tool_id)$")


def record_name(tool_id):
    if not isinstance(tool_id, str) or not NAME.fullmatch(tool_id):
        raise GateError("image gate: invalid tool id")
    return f"toolbox-image-{tool_id}.md"


def parse_front_matter(text):
    """Return the simple `key: value` front matter as a dict, or None."""
    lines = text.replace("\r\n", "\n").split("\n")
    if not lines or lines[0].strip() != "---":
        return None
    data = {}
    for line in lines[1:]:
        if line.strip() == "---":
            return data
        match = _KEY.match(line)
        if match:
            if match.group(1) in data:
                return None
            data[match.group(1)] = match.group(2).strip().strip("\"'")
    return None


PARSER_RANK = {"unimplemented": 0, "fixture_validated": 1, "live_validated": 2}


def check_parser_gate(tool: Tool, scope):
    """Refuse a run whose parser was not checked far enough.

    A placeholder approval (the synthetic lab) needs at least
    `fixture_validated`. Any other approval needs `live_validated`: the owner
    compared the parser with a real run of the tool.
    """
    have = getattr(tool, "parser_validation", "unimplemented")
    if is_dev() and tool.id in promoted():
        have = "live_validated"
    need = "fixture_validated" if scope.placeholder or is_dev() else "live_validated"
    if PARSER_RANK.get(have, 0) < PARSER_RANK[need]:
        raise GateError(
            f"parser gate: the parser of {tool.id} is {have}; a run with this approval "
            f"needs {need} (catalog field parser_status)")
    return have


def check_image_gate(tool: Tool, decisions_dir=DEFAULT_DECISIONS):
    """Return the accepted digest or raise GateError with a clear message."""
    digest = tool.image_digest
    if digest is None:
        raise GateError(
            f"image gate: {tool.id} has no image_digest in the catalog; the image is not "
            "accepted. The owner must pull by digest and record the digest first "
            "(see containers/toolbox/README.md)")
    if not DIGEST.fullmatch(digest):
        raise GateError(f"image gate: {tool.id} has an invalid image_digest")
    path = Path(decisions_dir) / record_name(tool.id)
    try:
        info = os.lstat(path)
        if not stat.S_ISREG(info.st_mode):
            raise GateError(f"image gate: the decision record for {tool.id} is not a regular file")
        with open(path, "rb") as handle:
            data = handle.read(MAX_RECORD_BYTES + 1)
    except FileNotFoundError:
        raise GateError(
            f"image gate: no decision record knowledge/decisions/{record_name(tool.id)}; "
            "the owner has not accepted this image") from None
    except OSError:
        raise GateError(f"image gate: the decision record for {tool.id} cannot be read") from None
    if len(data) > MAX_RECORD_BYTES:
        raise GateError("image gate: the decision record is too large")
    try:
        front = parse_front_matter(data.decode("utf-8"))
    except UnicodeDecodeError:
        front = None
    if front is None:
        raise GateError(f"image gate: the decision record for {tool.id} has no valid front matter")
    if front.get("status") != "accepted":
        raise GateError(f"image gate: the decision record for {tool.id} is not accepted")
    if front.get("image_digest") != digest:
        raise GateError(f"image gate: the record digest for {tool.id} differs from the catalog digest")
    if _PENDING.fullmatch(front.get("accepted_by", "")):
        raise GateError(f"image gate: the decision record for {tool.id} has no accepted_by")
    if "tool" in front and front["tool"] != tool.id:
        raise GateError(f"image gate: the decision record names a different tool")
    return digest
