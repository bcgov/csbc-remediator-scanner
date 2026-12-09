"""Redacted tail of a failed tool's stderr, kept in its run record so a non-zero exit can be diagnosed."""
import re

LINES = 40
LINE_CAP = 300
_SECRET = re.compile(
    r"(?i)(bearer|basic)\s+[A-Za-z0-9._~+/=-]+"
    r"|eyJ[A-Za-z0-9_-]{8,}(?:\.[A-Za-z0-9_-]*){0,2}"
    r"|((?:password|passwd|pwd|secret|token|api[_-]?key|authorization)[\w-]*\s*[=:]\s*)(?:(?:bearer|basic)\s+)?\S+")


def _sub(match):
    return (match.group(2) + "[redacted]") if match.group(2) else "[redacted]"


def redacted_tail(stderr: bytes, returncode, timed_out=False) -> str:
    """Last LINES lines of stderr with tokens/passwords replaced by [redacted]; empty when the run exited 0."""
    if returncode == 0 and not timed_out:
        return ""
    lines = stderr.decode("utf-8", "replace").splitlines()[-LINES:]
    return "\n".join(_SECRET.sub(_sub, line)[:LINE_CAP] for line in lines)
