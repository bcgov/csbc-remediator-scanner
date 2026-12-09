"""One ZAP container at a time on this PC (csbc-cnh.7.10).

A ZAP run waits here until no other ZAP run (any process) holds the lock file.
The kernel frees the lock when the holder ends, also on a crash."""

import contextlib
import fcntl
import os
import tempfile

LOCK_PATH = os.path.join(tempfile.gettempdir(), "csbc-zap.lock")


@contextlib.contextmanager
def one_zap(tool_id):
    """Hold the ZAP lock for a zap_* tool; any other tool passes through."""
    if not tool_id.startswith("zap"):
        yield
        return
    with open(LOCK_PATH, "a", encoding="utf-8") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)
