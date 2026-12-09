# Laboratory reports and experiments

Updated: 2026-11-03.

This folder preserves laboratory tests. It is not a list of confirmed
vulnerabilities or proof that the harness executed the entire pipeline.

| Document | Purpose |
|---|---|
| [Archify architecture material](../docs/brief/README.md) | Main visual overview; existing diagrams and interactive viewers |
| [Harness evaluation](../evaluation/README.md) | Results about the agent, not the applications |

## Organization

`knowledge/apps/<app>/discovered/` contains one file per finding.
Negative and informational cases remain in the reports, outside that list.
A finding with incomplete evidence states that limitation explicitly.

## Limits of this update

The synthetic laboratory (`example-api-os`) and the historical product reports were removed from this
public repository. The runnable checks are in `test/runtime/`,
`test/toolbox/`, `test/verification-pilot/` and `test/verification-copilot/`.

Redacted evidence, private tokens and executable scripts are different
artifacts. Do not store credentials in reports.
No documentation update represents owner acceptance.
