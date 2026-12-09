---
type: decision
tags: [architecture, reference, operations]
updated: 2026-11-12
source: explicit user confirmation and direct reading of the local presentation
---
# Architecture presentation reference

The user identified `Five_Layer_Agent_Architecture_v3.pptx` as the presentation
on which this project's architecture is based. The file is outside this checkout,
on the user's OneDrive Desktop. It was read locally on 2026-11-12.
All 16 slides and available speaker-note parts were inspected.
The slides contain no embedded pictures.

SHA-256: `92d0c2499930b4ae51cbbfa5134a707dd1a0e7a9c1874e8617f8f8a42183a363`.

## Conceptual model

The presentation defines five architectural responsibilities:

| Layer | Question | Repository mapping |
|---|---|---|
| Identity | Who is the agent? | `AGENTS.md` |
| Capabilities | What can the agent do? | `tools/` |
| Workflow (ICM) | What is the current work? | `pipeline/` and `CONTEXT.md` |
| Knowledge (OKF) | What does the agent know? | `knowledge/` |
| Governance | What can the agent change? | `governance/` |

Each layer has one responsibility. The presentation describes workflow states
as Intake, Analysis, Execution, Review, and Complete. The repository implements
its workflow as eight stages, 00 through 07. Do not replace those stage contracts
with the presentation's abstract state labels.

Operations is additional to the five-layer architecture. It measures how the
agent performs. The repository's six responsibility layers count those five
plus Operations; that count does not imply six core architectural layers.

The Agent Control Center sits above the agent system. Its proposed views are
Analytics, Readiness, Mission Control, Evaluations, Knowledge Health, and
Governance Metrics. These are presentation goals, not claims that every panel
or metric is implemented. The current dashboard is a local, static, read-only
view. `ops/README.md` identifies metrics that are not yet tracked.

The presentation recommends Observe, Suggest, Review, Approve, and Publish for
instruction learning. Agents stop at Suggest. Current governance keeps review,
approval, and publication human-only.

## Application to current work

Stage lifecycle hooks are capabilities that produce Operations records.
They do not add a core layer or take workflow authority from `pipeline/`.
Observability is not permission, acceptance, or automatic orchestration.
The reduced-interruption proposal remains suggested, not published.

This presentation is a conceptual reference, not a runtime instruction source.
It grants no assessment permission, stage acceptance, or policy-change approval.
No active instructions or presentation slides were changed during this reading.

Related: [Architecture](../../README.md#architecture),
[Operations](../../ops/README.md),
[Learning policy](../../governance/learning-policy.md).
