"""Registered worker capabilities: a small lookup, not hardcoded tool tuples.

A capability has `asset_keys(task)` (the asset keys it will anchor, known before it runs) and
`execute(task)` (its write-back result, shaped exactly like `fixtures.execute`'s return).
`engine.py` and `store.py` look up a capability here instead of hardcoding tool names; so does
`contracts.py` (to validate a copilot decision) and `main_agent.py` (to name tools in its prompt).
This registry is the single source of truth for which tool ids exist.

`observe_fixture` and `evaluate_fixture` wrap `fixtures.py` unchanged.
`scan_nmap` and `scan_zap` run a real toolbox tool (nmap / ZAP) against the
synthetic lab named by `task["target"]["lab_container"]`, through the toolbox
library directly (never a subprocess, never Docker from here). Both share the one `_scan`
helper; a scan result is always a CANDIDATE hypothesis: it never becomes `synthetic_pass`,
`synthetic_gap` (fixture-only verdicts) or `confirmed`. Proving a candidate
true, false or undecided is a later verification step, not built here."""

from .contracts import RuntimeFault
from .capability_base import APPROVAL_TOOLS, Capability, LAB_PORT, REMEDIATION_TOOL, VERIFY_TOOL, _fixture_capability, _host_key_for, _lab_container, _scan_container
from .capability_scan_results import _nmap_execute, _scan_asset_keys, _zap_execute
from .capability_scan_scope import _nmap_scope, _zap_scope
from .capability_scan_tools import tool_execute, tool_scope
from . import source_verify
from .capability_verify_run import _verify_execute
from .capability_verify_scope import _verify_scope
from . import fixtures, real_target, garage2_run, garage2_scope, remediation_gate, remediation_run  # fixtures re-exported: tests patch runtime.capabilities.fixtures
from .capability_base import FIXTURE_TOOLS, LAB_HOST, SCAN_TOOLS, TOOL_IDS, _run_id_for  # noqa: F401  (public names)
from .capability_scan_toolbox import GATE_SHADOW_ENV, TOOLBOX_OVERRIDES, _run_toolbox  # noqa: F401
from .capability_verify_scope import _lab_revision  # noqa: F401


def approval_scope(tool_id, task, payload=None):
    """The exact scope a human must approve before this capability runs, or None when it needs
    none. It is snapshotted when the approval is requested: what is approved is what runs."""
    if tool_id not in APPROVAL_TOOLS:
        return None
    real_target.refuse(task.get("target"), payload)
    if tool_id == VERIFY_TOOL and source_verify.is_source(payload):
        return source_verify.scope(task, payload)
    if tool_id == VERIFY_TOOL:
        return garage2_scope.build(task, payload) if garage2_scope.enabled() else _verify_scope(task, payload)
    if tool_id == REMEDIATION_TOOL:
        return remediation_gate.scope(task, payload)
    build = {"scan_nmap": _nmap_scope, "scan_tool": tool_scope}.get(tool_id, _zap_scope)
    return build(task, _scan_container(task), payload)


def _verify(task):
    """The engine that runs is the one named in the scope a person approved, never the live switch."""
    scope = (task.get("approval") or {}).get("scope") or {}
    if "source" in scope:
        return source_verify.execute(task)
    return garage2_run._verify_execute_v2(task) if scope.get("garage") == 2 else _verify_execute(task)


_REGISTRY = {
    "observe_fixture": _fixture_capability("observe_fixture"),
    "evaluate_fixture": _fixture_capability("evaluate_fixture"),
    "scan_nmap": Capability(_scan_asset_keys("scan_nmap", str(LAB_PORT)), _nmap_execute),
    "scan_zap": Capability(_scan_asset_keys("scan_zap", "route"), _zap_execute),
    "scan_tool": Capability(_scan_asset_keys("scan_tool", "tool"), tool_execute),
    VERIFY_TOOL: Capability(lambda task: (_host_key_for(VERIFY_TOOL, task),), _verify),
    REMEDIATION_TOOL: Capability(lambda task: (_host_key_for(REMEDIATION_TOOL, task),), remediation_run.execute),
}


def get(tool_id):
    capability = _REGISTRY.get(tool_id)
    if capability is None:
        raise RuntimeFault("No adapter is registered for this capability.")
    return capability
