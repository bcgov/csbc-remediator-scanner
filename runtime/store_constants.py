"""Shared constants and small helpers for the runtime store."""

import os
import stat
import uuid

from . import capabilities
from .contracts import RuntimeFault


# closed set (see fixtures.py for the fixture verdicts, capabilities.py for "candidate")
VERDICTS = ("not_evaluated", "synthetic_gap", "synthetic_pass", "undetermined", "candidate",
            "confirmed", "not_reproduced", "blocked")  # the last three: verifier results

# The verifier's own verdicts; a verification result outside this set counts as undetermined.
VERIFY_VERDICTS = ("undetermined", "blocked", "not_reproduced", "confirmed")


WRITEBACK_REQUIRED = frozenset({"phase", "summary", "assets", "verdict"})
WRITEBACK_ALLOWED = WRITEBACK_REQUIRED | {"fixture", "synthetic", "coverage", "evidence", "confidence"}
WRITEBACK_SUMMARY_MAX = 600  # a scan fact lists routes AND signals; give it room so nothing truncates
WRITEBACK_MAX_BYTES = 16384
FIXTURE_TOOLS = capabilities.FIXTURE_TOOLS
SCAN_TOOLS = capabilities.SCAN_TOOLS

# Each fixture tool's own phase (observe -> observation, evaluate -> evaluation); every scan is
# phase "scan". Built from the same tool-id tuples above instead of retyping the four tool ids.
EXPECTED_PHASE = dict(zip(FIXTURE_TOOLS, ("observation", "evaluation")))

EXPECTED_PHASE.update(dict.fromkeys(SCAN_TOOLS, "scan"))
EXPECTED_PHASE[capabilities.VERIFY_TOOL] = "verification"
EXPECTED_PHASE[capabilities.REMEDIATION_TOOL] = "remediation"


def _allowed_tools(task):
    """The tool ids a task may dispatch: the scan pair if it has a target, else the fixture pair."""
    return SCAN_TOOLS if task["target"] else FIXTURE_TOOLS


def new_id():
    return uuid.uuid4().hex


def private_file(path):
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077
            or info.st_uid != os.getuid()):
        raise RuntimeFault("Runtime files must be owned private regular files.",
                           "unsafe_storage")
