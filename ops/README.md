# Operations layer

How this agent is performing, not how it is built. This is run-level evidence,
not architecture.

## What is tracked today

The dev-only launcher also creates ignored `ops/runs/<run-id>/` records.
These hold bounded action/decision metadata and evidence links, not application
findings or owner acceptance. See [run-record coverage](../tools/run-records.md).
The run log still owns stage timestamps/status and measured operational metrics.
These local event timestamps describe attempts, not completed or accepted stages.
No automatic promotion to `test` or `main` is part of this MVP.

`ops/sandbox/` is ignored transient connectivity state, not durable run
evidence. Preserve logs needed for review in the relevant approved report before
cleanup. Local IDE and virtual-environment folders are also ignored; ignoring
does not remove files already tracked by Git.

`run-log.md` owns run-level operational facts. Application findings, owners, residuals, and
decisions belong in `knowledge/` and stage outputs, not in a second copy here.
- Test plan, results, runs, and patterns are in `evaluation/`, not here.
- `run-log.md` — start/end timestamps and token counts, one row per stage, per run.
- `governance/change-log.md` — governance metrics, read directly from its `State` column:
  Suggested, Approved, Rejected, Published (count rows by state). No separate file here
  duplicates that count.
- A dashboard view: `apps/control-center/generate.mjs` renders the two rows above, plus
  `knowledge/apps/<app>/index.md` (owner, fork, residuals, finding status), into a static
  local HTML file (`node apps/control-center/generate.mjs > ops/dashboard.html`). It is a
  read-only view of the files above, not a new source of data. See
  `apps/control-center/README.md`.

## What is not tracked yet
- Task completion rate, cost tracking, average execution time across runs.
- Readiness score (knowledge coverage, skills coverage, governance coverage).

These stay out of the dashboard until a stage actually records them in `run-log.md`
(per the rule below), not before.

## Rule
Do not report a metric this folder cannot measure today. Add the metric to
`run-log.md` first, then report it.

Test evidence lives in `evaluation/` (plan, results, runs, patterns).
