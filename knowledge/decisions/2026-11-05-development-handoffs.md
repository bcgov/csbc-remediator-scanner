---
type: decision
tags: [workflow, autonomy, authorization]
updated: 2026-11-05
source: user confirmation relayed by project coordinator
---
# Development handoffs with pending human acceptance

The user selected: "Continue between stages; record for review and keep
gates on risky actions (Recommended)" (translated from Spanish).
The user authorized the targeted Markdown instruction change in dev.

This supersedes only the between-stage acceptance gate in
[[2026-11-04-assessment-modes.md]]. Assessment modes and action permissions stay
unchanged.

The agent follows stages 00–06 in order. It verifies each required input and
output. It records evidence, decisions, limits, status, and the next stage in
existing outputs. It records timestamps and measured metrics in the run log.
It advances without repeated intermediate acceptance questions.
Human acceptance stays pending until an explicit owner decision is recorded.
Neither progress nor silence is acceptance.

The agent shows its plan and meaningful progress. It presents results after
the uninterrupted block or at a genuine gate. It stops for missing facts that
cannot be discovered, an unset scope, owner or target, a conflict, a material
decision, or a required sensitive-action permission.

This choice grants no permission for active tests, new targets, routes,
methods or identities, credentials, deployment, infrastructure administration,
destructive actions, or external publication and pull requests. Exact action
permissions remain required. A person still merges. Stage 06 waits for that
merge, and the next slice waits for the previous human merge.

Prompts guide the agent's judgment. Tools and scripts perform bounded
capabilities. Neither the launcher nor a tool selects or advances stages.
Static unit tests check instruction contracts, not runtime enforcement.

This decision accepts no assessment output and authorizes no live assessment.
No provider, dispatcher, or script change is part of it.

Related: [[../../AGENTS.md]] [[../../CONTEXT.md]]
[[../../governance/rules.md]]
