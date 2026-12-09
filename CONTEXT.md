# Routing
| If the task is... | Go to stage |
|---|---|
| Assess an explicitly named running application (default mode) | pipeline/00_discover |
| Review source code (only after the user explicitly selects source-only mode) | pipeline/00_discover |
| Load the agent's discovered findings and choose which to work | pipeline/01_triage |
| Write the acceptance criterion for one finding | pipeline/02_spec |
| Cut the fix into slices | pipeline/03_plan |
| Make synthetic test data | pipeline/04_testdata |
| Change code in the target fork | pipeline/05_patch |
| Check the fix against the original finding | pipeline/06_recheck |
| Publish the final report and optional report PR | pipeline/07_report |

Shared resources: governance/rules.md, governance/prompts/CONTEXT.md, knowledge/index.md

Order: run stages 00–07 in order. Do not skip a stage. In development, the agent
advances when the previous output is present and verified, without repeated
acceptance questions. Human acceptance is separate from technical readiness.

## Development handoff record
For new work, use the app/run/revision output paths in each stage contract.
Never use a legacy shared output as a new run's input. Read
`tools/stage-outputs.md` for bounded artifact I/O and the Handoff schema.
The agent selects the current stage and exact input revisions. The capability
does not select stages, authenticate approval, or grant action permission.
Resume only an explicitly selected assessment run with current permission.
The assessment ID is separate from the launcher ID; the engine's task id (32 hex, reports in `ops/reports/<task_id>/`) is a third id. A new run inherits no
acceptance or permissions. Historical outputs and links remain unchanged.

Before each transition, write the stage status, evidence links, checks and their
results, decisions and reasons, scope limits, and next stage in the existing stage
output and summary. Mark human acceptance as `pending` unless an explicit owner
decision exists. Record that decision and its source; never accept on the owner's
behalf. Do not relabel an unapproved gap as an accepted gap.

Use `ops/run-log.md` for run/stage timestamps, status, measured metrics, and links
to these records. Write `tokens: not available` when metrics are unavailable.
Keep durable application decisions in `knowledge/`; do not duplicate them in ops.
When the development launcher supplies a run context, follow
`tools/run-records.md` for concise structured action/decision events and links
to evidence. This complements stage outputs; it does not replace them or grant
permission. Do not record private reasoning or raw traffic. Missing telemetry
is a coverage limit, not evidence that an action or assessment succeeded.
Show the plan and meaningful progress. Present the results after the uninterrupted
block, or when a genuine gate stops it.

Advance only with complete required inputs and verification. Stop for missing
facts that cannot be discovered, an unset scope, owner or target, a conflict, a
material decision, or a sensitive-action permission required by
`governance/rules.md`. Record the blocker and the next required action.
Pending human acceptance alone does not block a transition. It does not authorize
an action, an accepted gap, a merge, or the next slice before human merge.

Reference: `benchmark/<app>/` holds copies of reference assessment assessments, used only to score the agent (see `evaluation/plan.md`).
Stages never read it. Run `pipeline/00_discover` first; it writes findings to `knowledge/apps/<app>/discovered/`.

For assessment, the running-application mode is the default; source-only mode
requires explicit selection and never contacts application endpoints. Run the pre-call scope check in `governance/rules.md` before any
capability call. `agentic.py` starts a provider
only; it does not select or advance a workflow stage.
