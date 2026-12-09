"""Human acceptance of toolbox image records: a proposed record becomes accepted under the typed name."""

import fnmatch
import re
from datetime import datetime, timezone

from . import admin_data


def accept_records(paths, name):
    """Set status: accepted, accepted_by and accepted_at in each proposed image record; others are untouched."""
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    for path in paths:
        if not fnmatch.fnmatch(path, admin_data.IMAGE_RECORDS):
            continue
        file = admin_data.ROOT / path
        head, sep, rest = file.read_text(encoding="utf-8").partition("\n---\n")
        if not re.search(r"^status: proposed$", head, re.M):
            continue
        head = re.sub(r"^status: proposed$", "status: accepted", head, flags=re.M)
        head = re.sub(r"^accepted_by:.*$", f"accepted_by: {name}\\naccepted_at: {today}", head, flags=re.M)
        file.write_text(head + sep + rest, encoding="utf-8")
