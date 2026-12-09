"""Security toolbox, phase 0 and phase 1, for CSBC Remediator Scanner.

This package is a library plus a CLI. It builds exact argv lists from the
catalog (config/tools.json), checks scope and approval, builds the container
command, parses bounded tool output as untrusted data and writes a run bundle.
It runs a real tool only through an injected runner and only after the image
gate passes. See knowledge/decisions/2026-11-19-security-toolbox.md.
"""

from .errors import ToolboxError

__all__ = ["ToolboxError"]
