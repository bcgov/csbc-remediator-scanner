"""Error types and safe text helpers shared by the toolbox modules."""

from __future__ import annotations

import re
import unicodedata

from ..run_report import looks_secret


class ToolboxError(ValueError):
    """Any refusal. The message names a field and a reason, never a value."""


class CatalogError(ToolboxError):
    """The catalog is unusable. Every tool is refused."""


class ArgvError(ToolboxError):
    """A value or an argv is outside the catalog rules."""


class ScopeError(ToolboxError):
    """The approval is missing, invalid, expired or does not match the call."""


class GateError(ToolboxError):
    """The image acceptance gate refused the tool."""


class RunnerError(ToolboxError):
    """The container command could not be built or the run failed."""


class ParserError(ToolboxError):
    """Tool output is unusable. The result is `unavailable`."""

    status = "unavailable"


class EvidenceError(ToolboxError):
    """The run bundle could not be written or failed verification."""


# Name patterns shared by the toolbox modules.
NAME = re.compile(r"^[a-z][a-z0-9_]{0,63}$")  # a tool id or an approval kind
RUN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,62}$")
DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
EGRESS_RULE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}$")
LAB_CONTAINER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,62}$")
OC_TUNNEL = re.compile(r"^oc-[a-z0-9-]{1,40}$")

WITHHELD = "message withheld: it looks like a credential"

_CONTROL_OR_FORMAT = ("Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp")
_ESCAPES = {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}


def safe_message(text):
    """Return text that is safe to print: no credential-like content."""
    text = str(text)
    text = "".join(c if c.isprintable() else " " for c in text)[:300]
    return WITHHELD if looks_secret(text) else text


def clean_text(value, limit):
    """Untrusted tool text to bounded display text.

    Removes control and format characters (including bidirectional marks),
    collapses white space, escapes markup characters and caps the length.
    Returns (text, was_truncated).
    """
    if not isinstance(value, str):
        raise ParserError("a text field is not a string")
    value = unicodedata.normalize("NFKC", value[: limit * 4 + 16])
    value = "".join(
        " " if (c in "\t\r\n" or unicodedata.category(c) == "Zs") else c
        for c in value
        if c in "\t\r\n" or unicodedata.category(c) not in _CONTROL_OR_FORMAT
    )
    value = " ".join(value.split())
    truncated = len(value) > limit
    value = value[:limit]
    value = "".join(_ESCAPES.get(c, c) for c in value)
    return value, truncated
