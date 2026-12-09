# Laboratory reports and experiments

Updated: 2026-11-03.

This folder preserves laboratory tests. It is not a list of confirmed
vulnerabilities or proof that the harness executed the entire pipeline.

| Document | Purpose |
|---|---|
| [Archify architecture material](../docs/brief/README.md) | Main visual overview; existing diagrams and interactive viewers |
| [Laboratory recommendations](reports/lab-recommendations.md) | Updated summary of improvements derived from these tests |
| [Comprehensive review](reports/product-review-2026-11-03.md) | Product diagnosis and proposals; snapshot before normalization |
| [Harness evaluation](../evaluation/README.md) | Results about the agent, not the applications |

## Organization

Product reports are grouped in `reports/` with English file names. 
Original versions are in `reports/archive/`,
marked as historical. Repository links were updated to the moved reports.
Do not use a historical file as the current pending-work list.
Current reports are in English. Spanish originals remain unchanged as historical
source records; translating a current report does not alter its source evidence.

`knowledge/apps/<app>/discovered/` contains one file per finding.
Negative and informational cases remain in the reports, outside that list.
A finding with incomplete evidence states that limitation explicitly.

## Limits of this update

The synthetic laboratory (`example-api-os`) was removed from this public repository. Reports under
`reports/` are historical records and do not reproduce here. The runnable checks are in `test/runtime/`,
`test/toolbox/`, `test/verification-pilot/` and `test/verification-copilot/`.

Redacted evidence, private tokens and executable scripts are different
artifacts. Do not store credentials in reports.
No documentation update represents owner acceptance.
