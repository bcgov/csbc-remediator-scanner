"""Keep a big toolbox record inside the write-back size limit; the full output stays in the run folder."""

import json
from collections import Counter

RANK = {"high": 0, "medium": 1, "low": 2, "info": 3}
BUDGET = 16384 - 3072  # fallback when the caller gives no `fits`; the real check is the fully serialized write-back size
TOP_STEPS = (20, 10, 5, 0)


def _dump(record):
    return json.dumps(record, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


def compact(normalized, fits=None):
    """Top N signals by severity stay; the rest become one summary (count + every rule name).
    `fits(evidence_json)` says whether the evidence fits once serialized inside the write-back body."""
    fits = fits or (lambda text: len(text) <= BUDGET)
    records = normalized.get("records") if isinstance(normalized, dict) else None
    signals = records.get("signals") if isinstance(records, dict) else None
    if not isinstance(signals, list) or fits(_dump(normalized)):
        return normalized
    ranked = sorted(signals, key=lambda s: RANK.get(s.get("tool_severity") if isinstance(s, dict) else None, 4))
    for keep in TOP_STEPS:
        rest = ranked[keep:]
        rules = Counter(str(s.get("name"))[:60] for s in rest if isinstance(s, dict))
        for cap in (len(rules), 15, 5, 0):  # every omitted rule name stays listed while it fits
            summary = {"aggregated": len(rest), "rules": dict(rules.most_common(cap))}
            if cap < len(rules):
                summary["rules_omitted"] = len(rules) - cap
            out = dict(normalized, records=dict(records, signals=ranked[:keep], signal_summary=summary,
                                                assets=records.get("assets", [])[:20]))
            if fits(_dump(out)):
                return out
    return out
