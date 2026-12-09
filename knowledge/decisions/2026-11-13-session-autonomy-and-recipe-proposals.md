---
type: decision
tags: [autonomy, onboarding, knowledge, authorization, development]
updated: 2026-11-13
source: user-requested local dev implementation
---
# Session autonomy and reviewed recipe proposals

Status: implemented locally on `dev`, not committed or pushed.

The user wants fewer repeated technical questions and more agent autonomy,
with consent requested in the initial welcome. The welcome combines the startup
menu with one explicit opt-in for autonomous-assistance mode. A yes permits
routine decisions within the confirmed scope and one narrowly defined
knowledge-only recipe PR for human review.

The opt-in is not target, owner, active-check, credential, infrastructure,
application-change, or merge authorization. Stage 00 prepares one consolidated
scope proposal with a separate explicit decision for each active check. The
agent may continue other authorized work when a generated check is not approved.
Host reconnaissance, owner authority, target-safety rules, and all existing
approval and acceptance gates remain in force.

Store app-specific recipes in `knowledge/apps/<app>/recipes/`. The recipe index
lists paths and status. Select only recipes marked `reviewed` and applicable to
the current app and verified technology/version. An absent recipe may produce
an `agent-generated, unreviewed` candidate, recorded in the report and run
record. That label does not authorize execution.

After the report, the opt-in permits a knowledge-only PR from a new branch based
on `dev` to `dev`. It may add the candidate and update the app recipe index only.
The recipe stays `candidate`; only a human reviewer may mark it `reviewed` after
accepting it. The agent must not edit active Knowledge directly, change its
instructions or application code, mark a candidate reviewed, merge, or activate
the candidate. A human must review and merge it before a future run can select
it. If PR publication is unavailable, keep candidate details in the report and
state the limitation.

This is the narrow user-approved local instruction change in `AGENTS.md`,
`pipeline/00_discover/CONTEXT.md`, `tools/run-records.md`, and
`knowledge/index.md`, with focused launcher and contract tests. It does not
change the general learning policy or introduce a new approval engine. No
target request, assessment, candidate execution, PR, merge, commit, or push
occurred in this development block.
