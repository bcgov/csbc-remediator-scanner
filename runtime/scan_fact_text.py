"""Short fact text for a scan result: what nmap and ZAP actually returned, so the agent has
service versions, discovered routes and signal names to combine. Bounded; no addresses."""
import html


def services(records):
    """Open ports as 'port/service product version', at most 4."""
    out = []
    for s in records.get("services") or []:
        if isinstance(s, dict) and s.get("state") == "open":
            out.append(" ".join(str(x) for x in (f"{s.get('port')}/{s.get('service') or '?'}", s.get("product"), s.get("version")) if x))
    return out[:4]


def signal_names(signals, limit=8):
    names = [html.unescape(s["name"])[:60] for s in signals if isinstance(s, dict) and isinstance(s.get("name"), str)]
    return names[:limit]
