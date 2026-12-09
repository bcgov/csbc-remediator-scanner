---
type: decision
tags: [tools, report, verification]
updated: 2026-11-19
source: explicit owner request in the current conversation
---
# Run report generator

The owner asked that runs produce a report like the verification evidence pack.

## Decision

- `tools/run_report.py` builds `report.json` and `report.md` from a toolbox run
  bundle. Format and rules are in `tools/run-report.md`.
- It keeps only what the toolbox bundle uses: scenarios, tool runs, findings,
  not run items, approvals and remaining items. There is no HTML output, no
  test or coverage section and no environment collector.

## Boundaries

- A report is not an assessment verdict, an attestation or an owner approval.
- The generator fails closed on a missing evidence file or a credential-like
  value. It states mismatches and placeholder approvals.
- It makes no OWASP or CWE claim and runs no scanner.
- This record does not approve a target, a scan or a merge.

## Hardening

- A confirmed scenario or finding needs a result document with a result schema
  id, a matching phase and executor (scenarios), and a non-empty limitations
  list. One result file backs one scenario.
- The secret filter covers prefixed and suffixed key names, known token shapes,
  command-line flags, empty-user URLs and common encodings. It runs on every
  identifier-class value, covers non-string values under credential keys in
  JSON evidence, and has a bounded scan cost.
- The banner text follows the counts and names the placeholder-approval caveat.
  The report never says "pass".
- The digests are not a signature.
