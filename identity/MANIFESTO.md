# Architecture manifesto

## Purpose and authority

One agent assesses approved running applications and guides remediation.
The architecture separates responsibilities, not agents or deployed services.
Source-only analysis is a separate, explicitly selected mode.

This manifesto records product principles and architecture intent. It is not
a startup instruction, workflow authority, permission record, or readiness
certificate. It does not change active instructions. Operational details stay
in [AGENTS.md](AGENTS.md), [routing](../CONTEXT.md), the
[stage contracts](../pipeline/README.md), and [governance](../governance/rules.md).
Those contracts govern execution if a summary here differs.

## Five core responsibilities

| Layer | Question | Source of responsibility |
|---|---|---|
| Identity | Who is the agent? | [AGENTS.md](AGENTS.md): purpose, behavior, and target model |
| Capabilities | What can it do? | [tools/](../tools/README.md): approved actions and helpers |
| Workflow (ICM) | What is the current work? | [pipeline/](../pipeline/README.md) and [CONTEXT.md](../CONTEXT.md): stages, inputs, outputs, and handoffs |
| Knowledge (OKF) | What does it know? | [knowledge/](../knowledge/index.md): application facts, evidence, owners, and decisions |
| Governance | What may it change? | [governance/](../governance/rules.md): scope, permissions, review, and change control |

[Operations](../ops/README.md) observes performance across these responsibilities.
It is an additional plane, not a sixth core architectural layer.
The Control Center reads operational evidence. It does not run the scanner,
approve work, or advance stages.

`pipeline/` owns workflow order. `agentic.py` starts the selected provider.
A launcher, tool, hook, or dashboard does not gain workflow authority.
The abstract ICM states are not replacements for scanner stage contracts.

## Autonomy within boundaries

The goal is fewer redundant interruptions, not fewer safeguards.
The agent can continue verified development handoffs under the current
contracts while owner acceptance remains pending. Readiness, acceptance,
and action permission are separate facts.

Permission belongs to an exact assessment run and scope. A prior run,
successful connection, credential, passed check, or completed event does
not authorize another action. Active tests and infrastructure or credential
actions have separate approval gates. Human merge and required acceptance
remain human decisions. The local stage-07 contract requires owner acceptance
of stage 06 before reporting.

Missing inputs, unclear scope, material conflicts, required permissions,
and host-safety gates stop work. These boundaries follow
[governance](../governance/rules.md); this manifesto does not replace its rules.
The reduced-interruption proposal remains suggested, not published.

## Evidence before claims

Findings and remediation status depend on original evidence and rechecks,
not a diagram, report, dashboard, or closed issue alone.
Knowledge owns durable application facts and decisions. Operations owns
run-level observations and measured metrics. Neither creates a second,
conflicting source of truth.

The explicit `stage_enter` and `stage_exit` hooks record caller-reported
lifecycle states through the existing recorder. They do not enforce readiness,
accept outputs, authorize actions, or advance stages. Coverage remains partial.
[Run records](../tools/run-records.md) link bounded metadata to evidence;
they are not conversation transcripts, private reasoning, or raw traffic.
Unknown measurements stay unavailable. An attempt is not a confirmed result.

## Learning under human control

The learning path is Observe, Suggest, Review, Approve, and Publish.
The agent stops at Suggest. Humans review, approve or reject, and publish
changes to live instructions under the
[learning policy](../governance/learning-policy.md).
More telemetry does not grant self-modification or publication rights.

## Current implementation and future direction

Snapshot: 2026-11-12.

The local provider is chat-only; it has no tool dispatcher.
The current Control Center is a static, read-only view.
Explicit lifecycle hooks and stage 07 are local development extensions.
They are not committed-source claims at the diagrams' pinned ccee30c baseline.
This manifesto does not promote them to `test` or `main`.

Broader Analytics, Readiness, Mission Control, Evaluations, Knowledge Health,
and Governance Metrics panels describe a direction, not completed features.
[Operations](../ops/README.md) identifies metrics that are not tracked today.
The product is not certified or ready for autonomous production assessment.

The user-confirmed [PowerPoint reference](../knowledge/decisions/2026-11-12-architecture-presentation-reference.md)
defines the conceptual model. The Archify layers diagram (`ops/architecture.html`)
visualizes that model and marks local extensions separately.
Presentations explain architecture; repository evidence establishes implementation.
