---
type: decision
tags: [assessment, authorization, workflow]
updated: 2026-11-04
source: user confirmation
---
# Assessment modes and initial permission

The user approved two separate assessment modes:

- Running-application assessment is the default. It does not require source code.
- Source-only analysis requires the user's explicit selection.
- Every run records the exact target, named owner, data classification and
  permitted data, routes, methods, and request and time limits.
- Initial running-mode permission covers only bounded connectivity and
  non-invasive attack-surface reconnaissance. Each active test needs separate,
  specific approval.
- Source-only work does not contact application endpoints, run the application,
  or perform dynamic tests.
- Deployment, infrastructure changes, credential creation, seeding,
  state-changing requests, and tunnel management need separate authorization.
- Human acceptance remains required between stages. The agent does not accept
  its own output or advance the pipeline.
- `agentic.py` remains a provider launcher. The local provider remains chat
  without a tool dispatcher.

The user explicitly approved implementation with: "Yes, implement this
contract in dev" (translated from Spanish). This approval publishes the instruction change. It does not
authorize a target assessment or accept any assessment output.

Related: [[../../AGENTS.md]] [[../../governance/rules.md]]
