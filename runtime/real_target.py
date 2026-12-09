"""Hard block: a real deployment (production namespaces and hosts) is never a target.

The refusal is a RuntimeFault, so the tick records it and nothing is sent. Targets stay the Docker lab and the
oc_tunnel apps of config/portfolio.json. Set CSBC_REAL_TARGET_PATTERN (a regex) to name your own production hosts."""

import json
import os
import re

from .contracts import RuntimeFault

REAL = re.compile(os.environ.get("CSBC_REAL_TARGET_PATTERN")
                  or r"ns-example-prod|(?:^|[^a-z0-9-])(?:[a-z0-9-]+\.)*prod\.example\.com|apps\.cluster\.example\.com", re.I)


def refuse(*parts):
    """Raise when any part (target, URL, route host, payload) names a real deployment."""
    for part in parts:
        text = part if isinstance(part, str) else json.dumps(part, default=str)
        hit = REAL.search(text or "")
        if hit:
            raise RuntimeFault(f"Refused: '{hit.group(0).strip('.')}' is a real deployment, never a scan target. Nothing was sent.",
                               code="invalid_agent_decision")
