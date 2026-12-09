# Agent Control Center (local dashboard)

A single static HTML file that shows this agent's own tracked state: runs,
finding records, app ownership, and governance decisions. The generator and
dashboard make no network calls. Nothing here runs as a server.

## Views

- **Overview:** counts from the parsed source tables, finding outcome labels,
  source links, and coverage limits. Counts do not measure vulnerabilities,
  readiness, or endpoint coverage.
- **Findings:** recorded results and notes from app indexes. Filter by app and
  result, search the records, and expand a row for its source. A valid app-local
  Markdown link in a finding ID opens the original document.
- **Mission Control:** run sections in source order. Expand a run for recorded
  stages, timestamps, durations, and tokens. No progress or acceptance is inferred.
- **Evidence & Tests:** finding-to-document reference maps and recorded
  event-to-evidence diagrams. Each event keeps its provider session and optional
  assessment identity separate. Missing links remain missing; a completed event
  is not a passed test or a fixed finding. Digests are displayed, not recomputed.
- **Agents & Connections:** the two supported provider types and historical
  local session contexts. Current installation, authentication and connectivity
  are not tested. No connection or external agent is activated.
- **Knowledge Health:** owners, forks, residuals, finding summaries, and optional
  app-scoped asset observations and lesson registry rows. Search and filter by
  application. Review labels are reported claims, not authenticated decisions.
- **Governance Metrics:** instruction-change states and reviewers. These are
  not permissions to assess a target.

Each record view has its own search. All filters work locally. Clear filters
restores all records in that view. Navigation uses URL fragments, so a link
ending in `#findings` opens that view directly.

The UI supports light and dark themes, keyboard navigation, responsive layouts,
and visible empty/error states. Theme choices last for the current page only.
Without JavaScript, all records remain visible. Search and filters are hidden.

## Run it

```sh
node apps/control-center/generate.mjs > ops/dashboard.html
```

Then open `ops/dashboard.html` in a browser. Re-run the command any time you
want a fresh snapshot; it is not a live process. Keep the HTML at this path
for its relative source links to work.

Use **Print / Save PDF** to print all seven views, not just the active view or
filtered rows. Record details expand for printing and return to their prior
state after printing. This exports a data snapshot, not an assessment report.

The snapshot contains internal app metadata. It is not a public demo. Review
its content before sharing it or a PDF export.

## Diagnostics and local checks

The generator reads only the first table in each source section. It checks
required columns, separators, and row widths. Missing, unreadable, or malformed
inputs produce a visible warning panel. Invalid rows are excluded. Warnings
mean that the displayed records can be incomplete.

Local run metadata is optional. If `ops/runs/` is absent, the new views show
explicit empty states. Invalid contexts or event lines produce diagnostics.
There is no fallback to another session or an inferred assessment.

Run the local fixture tests with:

```sh
node --test evaluation/test_control_center.mjs
```

These tests do not use network services or modify repository data.

## What it reads (and only this)
| Panel | Source file(s) |
|---|---|
| Overview | Counts and labels from the source tables below |
| Findings | `knowledge/apps/<app>/index.md` — ID, Result, and optional Notes |
| Mission Control | `ops/run-log.md` — one row per logged run/stage |
| Evidence & Tests | App indexes plus allowlisted metadata from `ops/runs/<session>/events.jsonl` |
| Agents & Connections | `ops/runs/<session>/context.json` plus imported event counts |
| Knowledge Health | `knowledge/apps/<app>/index.md`, optional `assets.md` and `lessons/index.md` — allowlisted table fields only |
| Governance Metrics | `governance/change-log.md` — counted directly from its `State` column, per `ops/README.md` |

## What it does not do
- No network calls or npm packages. Node built-ins only.
- Does not estimate a value a source file does not record (shows "n/a" instead,
  matching `identity/AGENTS.md`'s "Do not estimate tokens" rule).
- Does not add a metric `ops/README.md` says is "not tracked yet" (task
  completion rate, cost tracking, readiness score, skill usage). Those stay
  listed as a gap in the dashboard's footer until `ops/run-log.md` tracks them.
- Flags, but does not hide, an app with no named owner (`knowledge/rules.md`:
  "Do not start a finding if no owner is named").
- Does not run checks, accept findings, approve work, or advance stages.
- Does not read finding/evidence bodies, benchmark answers, private runtime
  configuration, or target traffic.
  Source links open documents only when the user selects them.
- Does not interpret source Markdown as HTML. Record text is escaped. Finding
  links can point only to Markdown files inside that app's directory.
- Includes a restrictive Content Security Policy. The generator hashes its
  embedded script and styles after normalizing line endings. There are no
  external scripts, fonts, or style sheets.

## Implementation

`generate.mjs` validates the source tables and renders the HTML. It embeds
`dashboard.css` and `dashboard.js` from this directory. The output remains one
file. The browser code handles navigation, filters, theme switching and print
only. Source files remain the system of record.

`observations.mjs` reads bounded local contexts and JSONL event records. It
exports only session/provider identity, timestamps, stage, kind, execution
status, tool reference, assessment labels, approval status/reference and
evidence reference/digest/size. It does not export event summaries, parameters,
errors, limits, HTTP fragments or arbitrary extra fields. A provider record
does not prove a live connection. An approval field does not authenticate a
human.

The reader rejects symlink directories/files, non-regular files, mixed session
identities and unsafe references. Limits are 200 sessions, 8 KiB per context or
event, 1 MiB per event log, 1,000 events per session and 5,000 events total.
Oversized inputs are excluded with diagnostics, not silently sampled.

Finding/event links require the exact app label and either a reference to the
finding's app-local document or a canonical stage artifact path with the same
assessment run and finding ID. The UI does not join by finding ID alone, guess
a sequence from timestamps, or treat recorded reference hashes as verified
evidence. It does not parse free-text notes into test verdicts.

The connection area is deliberately informational. Configuring providers or
importing results from external agents requires a separate integration decision.
Use the existing terminal launcher to select a provider.

## Optional Knowledge registries

Use the existing templates in `knowledge/apps/`. No application records are
created by the dashboard. An absent index means no records are registered,
not that no assets or useful lessons exist.

Asset indexes expose ID, kind, component, observed technology/version, evidence
date, recorded status, evidence reference, recorded digest and limits. Lesson
indexes expose ID, reported status, applicability, app-local lesson path,
primary evidence reference, recorded digest and review decision reference.
Candidates remain proposals. No lesson is selected, injected or activated.

Each optional index is limited to 64 KiB and 200 rows. Each cell is limited to
512 characters. The reader accepts the exact template headers and three simple
frontmatter scalars: `type`, `schema_version` and `app_id`. The schema must be
version 1 and the app ID must match the containing directory. This is not a
general YAML parser. Duplicate IDs within an index are excluded; the same ID
can belong to different apps.

Invalid rows, headers, dates, status values, digests and references produce
visible diagnostics. Oversized indexes are excluded, not silently sampled.
Symlink files/directories and non-regular files are rejected. Evidence links
stay under `pipeline/` or `knowledge/`; lesson links must match
`lessons/<lesson-id>.md`. A reported `reviewed` row requires a local
`knowledge/decisions/` reference.

The generator does not read lesson, decision or evidence bodies. It does not
check their existence, recompute hashes or authenticate a reviewer. Registry
text must remain reviewed metadata, without secrets or personal data. No
permission, lesson adoption or workflow transition follows from a displayed row.
Garage verification results are not imported by this reader.

This uses Node built-ins and browser APIs. It adds no framework, build step,
server, database, or package dependency. The UI is an independent implementation;
it contains no copied code from other tools.

See `knowledge/decisions/2026-10-29-control-center-dashboard.md` for the
owner approval that added this tool.
