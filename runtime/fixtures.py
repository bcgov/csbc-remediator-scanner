"""Owned synthetic evidence, never HTTP clients or assessment verdicts."""

from .contracts import RuntimeFault


ASSETS = (
    {"key": "app", "kind": "application", "label": "Synthetic access-control app"},
    {"key": "service", "kind": "service", "label": "Fixture API"},
    {"key": "endpoint", "kind": "endpoint", "label": "Fixture record endpoint"},
)


def asset_keys(tool):
    """Asset keys a registered capability will anchor. Both fixture tools see every asset."""
    if tool not in ("observe_fixture", "evaluate_fixture"):
        raise RuntimeFault("No adapter is registered for this capability.")
    return tuple(asset["key"] for asset in ASSETS)


def execute(tool, fixture):
    assets = [dict(asset) for asset in ASSETS]
    if tool == "observe_fixture":
        return {
            "phase": "observation", "fixture": fixture, "synthetic": True,
            "summary": "Loaded three asset observations from the built-in fixture.",
            "assets": assets, "verdict": "not_evaluated",
        }
    if tool != "evaluate_fixture":
        raise RuntimeFault("No adapter is registered for this capability.")
    outcomes = {
        "access-control-gap": ("synthetic_gap", "Fixture data permits a cross-owner read."),
        "access-control-fixed": ("synthetic_pass", "Fixture data denies a cross-owner read."),
        "insufficient-evidence": ("undetermined", "Fixture data lacks an owner comparison."),
    }
    if fixture not in outcomes:
        raise RuntimeFault("Unknown fixture.", "invalid_request")
    verdict, summary = outcomes[fixture]
    return {
        "phase": "evaluation", "fixture": fixture, "synthetic": True,
        "summary": summary, "assets": assets, "verdict": verdict,
        "coverage": "Built-in fixture evaluation only; no application was tested.",
    }
