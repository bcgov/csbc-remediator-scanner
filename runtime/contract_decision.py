"""The Main Agent decision: the only shapes the planner may propose."""

from dataclasses import dataclass
import json
import re

from .contract_checks import RuntimeFault, object_only


SEVERITIES = ("critical", "high", "medium", "low")


VULNCLASS = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}\Z")

# An absolute path the agent may point a scan at: "/" then safe path chars, no scheme or query.
ROUTE = re.compile(r"/[A-Za-z0-9._~/-]{0,200}\Z")


def _choices(value):
    """The optional agent choices {"methods": [...], "mode": "...", "route": "/..."}; each must be
    in the catalog, and the route a safe absolute path. The agent picks where/how to scan; the one
    Authorize-all (custom) click is what authorizes those choices, not a per-path gate."""
    from . import method_catalog, scan_modes  # deferred: contracts imports this module
    chosen = {}
    if "methods" in value:
        asked, known = value["methods"], method_catalog.http_methods()
        if (not isinstance(asked, list) or not asked or len(asked) > len(known)
                or not all(isinstance(m, str) and m.upper() in known for m in asked)):
            raise RuntimeFault("Main Agent proposed methods outside the catalog.", "invalid_agent_decision")
        chosen["methods"] = [m for m in known if m in {x.upper() for x in asked}]
    if "mode" in value:
        if not scan_modes.is_mode(value["mode"]):
            raise RuntimeFault("Main Agent proposed a scan mode outside the catalog.", "invalid_agent_decision")
        chosen["mode"] = value["mode"]
    if "route" in value:
        if not isinstance(value["route"], str) or not ROUTE.match(value["route"]):
            raise RuntimeFault("Main Agent proposed a route that is not a safe absolute path.", "invalid_agent_decision")
        chosen["route"] = value["route"]
    return chosen


def _shape(value, required, optional=()):
    """object_only for a Main Agent decision: a bad shape is a referee strike, not a task block."""
    try:
        return object_only(value, required, optional)
    except RuntimeFault as error:
        raise RuntimeFault(str(error), "invalid_agent_decision") from error


@dataclass(frozen=True)
class Decision:
    action: str
    tool: str | None = None
    payload: dict | None = None  # only for verify_candidate: {"recipe": ..., "tags": ...}

    @classmethod
    def parse(cls, value):
        if value == {"action": "finish"}:
            return cls("finish")
        # Deferred: capabilities.py imports this module (for RuntimeFault), so this import
        # must happen at call time, not at module load, to avoid a circular import.
        from . import capabilities
        if isinstance(value, dict) and value.get("tool") == capabilities.VERIFY_TOOL:
            # The agent's hypothesis test. Only its shape is checked here; the verifier contract
            # (tools/verification) validates the recipe itself when the human gate is built.
            _shape(value, {"action", "tool", "recipe", "tags"}, ("why", "methods", "mode"))
            tags = _shape(value["tags"], {"vulnclass", "severity"}, ("recommendation", "cwe", "cvss", "origin", "based_on"))
            note = tags.get("recommendation", "")  # optional advice text; the report validates it fully
            why = value.get("why", "")  # own-path marker: required text when present
            if (value["action"] != "dispatch" or not isinstance(value["recipe"], dict)
                    or not isinstance(note, str)
                    or not isinstance(tags.get("cwe", ""), (str, int)) or len(str(tags.get("cwe", ""))) > 12
                    or not isinstance(tags.get("cvss", ""), str) or len(tags.get("cvss", "")) > 200
                    or tags.get("origin", "agent-found") != "agent-found"
                    or not isinstance(tags.get("based_on", ""), str) or len(tags.get("based_on", "")) > 300
                    or ("origin" in tags) != bool(str(tags.get("based_on", "")).strip())
                    or not isinstance(why, str) or ("why" in value and not why.strip()) or len(why) > 300
                    or len(json.dumps(value["recipe"])) > 4096
                    or not isinstance(tags["vulnclass"], str) or not VULNCLASS.match(tags["vulnclass"])
                    or tags["severity"] not in SEVERITIES):
                raise RuntimeFault("Main Agent proposed an invalid verification.", "invalid_agent_decision")
            return cls("dispatch", value["tool"], {"recipe": value["recipe"], "tags": tags,
                                                    **({"why": why.strip()} if "why" in value else {}),
                                                    **_choices(value)})
        _shape(value, {"action", "tool"}, ("methods", "mode", "route", "why"))
        why = value.get("why", "")  # scan reason: plain text, same cap as verify; recorded, never an own-path marker
        if not isinstance(why, str) or ("why" in value and not why.strip()) or len(why) > 300:
            raise RuntimeFault("Main Agent gave an invalid reason for the scan.", "invalid_agent_decision")
        if value["action"] != "dispatch" or value["tool"] not in capabilities.TOOL_IDS:
            raise RuntimeFault("Main Agent proposed an unregistered capability.",
                               "invalid_agent_decision")
        chosen = _choices(value)
        if why.strip():
            chosen["scan_why"] = why.strip()
        return cls("dispatch", value["tool"], chosen or None)
