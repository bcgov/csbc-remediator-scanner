"""The browser script /live.js, joined from the small parts in ui_assets/live/.

The parts are slices of one script, cut at line boundaries and joined in file-name order, so
the served bytes are exactly what the single large file used to be.
"""

from pathlib import Path

PARTS_DIR = Path(__file__).resolve().parent / "ui_assets" / "live"


def read_bundle():
    """The joined script as bytes; raises OSError when no part exists."""
    parts = sorted(PARTS_DIR.glob("*.js"))
    if not parts:
        raise OSError("no live.js parts found")
    return b"".join(part.read_bytes() for part in parts)
