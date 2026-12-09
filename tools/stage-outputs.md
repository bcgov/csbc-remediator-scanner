# New stage artifacts

The stage contracts own output paths and required inputs. This document describes
the bounded capability used to write and validate the agent's explicit choices.
It does not schedule stages, select revisions, scan targets, or authenticate humans.
The owner approved this local change in
[the isolation decision](../knowledge/decisions/2026-11-05-output-isolation.md).
All historical outputs and links remain unchanged.

## Identity and exact paths

Use the exact registered app directory name. App and finding IDs use
`[A-Za-z0-9][A-Za-z0-9_-]{0,63}`. Preserve capitalization. Reject ambiguous
case-insensitive app registrations, aliases, Unicode, encoded characters,
and path separators. A finding's durable identity is `(app_id, finding_id)`.
Do not rename historical AC IDs. New AC references include app, finding ID,
spec revision, and AC ID.

Use a new random UUID encoded as 32 lowercase hexadecimal characters for an
assessment. Do not use dates or inherit the launcher session ID.
Resume requires the owner-selected assessment run and current permission.
App and mode bindings cannot change. Each new run starts without permissions
or acceptance inherited from earlier work.

Stages 00/01/07 use `pipeline/<stage>/output/<app>/<run>/<revision>/`.
Stages 02-06 add `findings/<finding-id>/` before the revision.
Revisions range from `r0001` to `r9999`. Initial discovery uses `r0001`.
Do not infer a revision from modification time, sorting, or "latest".
A verified delivery is immutable. Corrections require another explicit revision.
An interrupted write reserves an incomplete revision. Stop and record that
limit; do not reuse or silently delete the reservation.

The capability uses POSIX directory descriptors and no-follow opens for every
ancestor and file. It rejects symlinks, traversal, non-regular files, unsafe
names, and overwritten revisions. Unsupported platforms fail explicitly.
An advisory directory lock serializes cooperating run bindings and revision
reservations. It adds no lock file, findings store, or stage scheduler.
It writes the primary output last. Validation checks every delivery member.
This is local integrity checking, not a tamper-proof audit trail.

## Prior scope decision

Before any target action, record the owner's exact approved run scope in
`knowledge/decisions/<decision-id>.json`. This is the durable owner decision,
not another findings database. The agent must check governance before recording
it. The capability does not generate or approve scope decisions.

Required shape:

```json
{
  "app_id": "sample-app",
  "assessment_run_id": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "mode": "source-only",
  "owner": "sample-owner",
  "target": "Explicitly selected repository and revision",
  "scope": "Explicitly permitted source paths; no endpoint contact",
  "approval": {
    "status": "approved",
    "actor": "sample-owner",
    "source": {"path": "knowledge/decisions/owner-source.md", "sha256": "<64 lowercase hex characters>"}
  }
}
```

This inert example grants no permission. Replace every placeholder.
Use `running-application` or `source-only` as the mode.
The exact target and scope must contain all facts required by governance:
running-target owner, data classification, allowed data, routes, methods,
request/time limits, or the selected source repository, revision, and paths.
Missing facts are a gate. A nonempty string is not proof of complete scope.
For running discovery, include the exact route, check IDs and classifications,
per-check method/path and query allowlists, approved data/identity references,
aggregate and per-check request/time budgets, request timeouts, stop conditions,
and actual approval sources required by `pipeline/00_discover/CONTEXT.md`.
Use the existing scope decision; do not create a second authorization database.
The current capability checks metadata and digests, not these semantic facts or
runtime budget enforcement. The agent must verify them before each action.
Sandbox consent, connectivity, and login are not permission.
Source mode and running mode remain separate. This change does not resolve
their remediation boundary or authorize source access under running permission.
Do not assess production or use production credentials.

The owner must match `Owner who merges:` in the app index.
The approval source must exist with its exact byte digest. Metadata checks
do not prove who authored that source. Verify the actual human decision.
Record exact active-test, credential, fixture-loading, tunnel, infrastructure,
publication, and PR permissions separately before each sensitive action.

## Handoff and artifact writes

Use `python3 tools/stage_outputs.py write` with one reviewed JSON request on
stdin: `{"handoff": {...}, "files": {"spec.md": "...", "summary.md": "..."}}`.
The root defaults to this checkout. `--root` is for offline fixture roots only.
No target action is dispatched.

Required Handoff fields:

| Field | Value |
|---|---|
| `schema_version` | Integer `2` |
| `app_id`, `assessment_run_id`, `stage`, `revision`, `finding_id` | Exact path identity; finding_id is null in 00/01/07 |
| `mode` | `running-application` or `source-only` |
| `scope_ref` | `{path, sha256}` for the prior approved scope decision |
| `inputs` | Explicit role/reference/decision objects, at most 16 |
| `verification` | `{status, checks}`; status is pending, verified, failed, or blocked |
| `acceptance` | Always `pending` at artifact creation; later decisions remain external |
| `decision_refs` | Exact `{path, sha256}` links to existing decisions, at most 16 |
| `limits`, `next_stage`, `blocker` | Short observed limits and contractual next action; no private reasoning |

Each check is `{name, result, evidence: {path, sha256}}`.
Results are `passed`, `failed`, or `not-tested`. Verified delivery requires
nonempty passed checks with existing evidence or evidence included in this write.
These assertions must match the actual checks. The capability does not run them.
It does not prove remediation, scope completeness, fixture semantics, or owner identity.
Unavailable inputs block a verified delivery; describe missing-input blockers
in the current stage's existing records instead of inventing dependencies.

Allowed files are the stage's primary filename, `summary.md`, reviewed files
under `evidence/`, and stage 04's flat `fixtures/` files. Every delivery includes
primary and summary. The summary's 15-line limit excludes structured Handoff.
Files are UTF-8 text, with at most 64 files and 1 MiB per file/request.
Paths have at most 512 characters. Exceeding a bound fails, never truncates.
The writer adds identical Handoff blocks to primary and summary.

An `artifacts` map is computed, never supplied. It covers each file's content
digest before Handoff insertion. This avoids circular hashes for primary and
summary. Dependency and human-decision references always hash full final bytes,
including Handoff. Changing metadata or any member invalidates exact references.
Do not put a Handoff block into the submitted file text yourself.
Raw evidence can be included under `evidence/` with a check reference computed
from those bytes. The primary is not its own check evidence.
Review and redact evidence before writing it; there is no automatic DLP here.

00 writes `evidence/<finding-id>-original.md` for each confirmed finding.
Retain the original text and its link to the durable knowledge record.
This is evidence of that scan, not a second mutable finding record.
Later knowledge updates cannot alter this snapshot silently.
Do not count a hypothesis or a historical record as newly confirmed.

The write result is the primary's exact `{path, sha256}` reference.
To validate an explicitly chosen input, send that reference to
`python3 tools/stage_outputs.py validate`. Success reports `verified-metadata`,
not accepted, fixed, or authorized. Stop on nonzero failure and inspect locally.
No command chooses the next stage or writes a human acceptance decision.

## Input roles and acceptance

Each input is `{"role": "...", "reference": {"path": "...", "sha256": "..."},
"decision": null}`. Required roles:

| Consumer stage | Roles |
|---|---|
| 00 | none |
| 01 | discover |
| 02 | triage, original |
| 03 | spec |
| 04 | spec, plan, original |
| 05 | plan, spec, testdata |
| 06 | original, testdata, patch |
| 07 | discover, one or more accepted-recheck |

An original role references the full-byte digest of the selected discovery's
`evidence/<finding-id>-original.md`. Other roles reference primary outputs.
All dependencies must share app/run/mode/scope and consistent ancestor revisions.
Stages 02-06 also share finding identity. There is no fallback to legacy,
another app, another run, or a merely existing `discovered/` directory.
Verified inputs may have pending acceptance in development. That grants no
action permission or gap acceptance.

06's patch input requires `decision` for `human-merge`. 07's accepted-recheck
inputs require `decision` for `acceptance`. These decisions stay in
`knowledge/decisions/` and use this exact shape:

```json
{
  "kind": "acceptance",
  "status": "accepted",
  "actor": "sample-owner",
  "date": "2026-11-05",
  "source": {"path": "knowledge/decisions/owner-source.md", "sha256": "<source digest>"},
  "artifacts": [
    {"path": "<exact primary path>", "sha256": "<full-byte digest>"},
    {"path": "<exact summary path>", "sha256": "<full-byte digest>"}
  ]
}
```

Use `human-merge` for merge evidence. This example is inert and not approval.
Include the exact complete artifact set, including evidence and fixtures.
The source must record the real owner decision; validate its authorship outside
the capability. Do not accept on the owner's behalf. A merge decision must
identify the actual human merge and target revision, not an open PR.
A new revision or changed member requires a new decision.
Never modify accepted bytes just to change `pending` to `accepted`.
07 aggregates only explicitly accepted rechecks from the same app/run.
No recheck or dummy finding is invented for a scan with zero findings.
The owner must resolve its separate closure gate.

## Recorder compatibility and coverage

Launcher `run_id` remains a provider-session ID.
Optional event `assessment` labels contain `app_id`, `assessment_run_id`, and
the canonical discovery `context` path. They do not approve or validate it.
Instrumented scripts can inherit `CSBC_APP_ID`,
`CSBC_ASSESSMENT_RUN_ID`, and `CSBC_ASSESSMENT_CONTEXT` together.
Incomplete or mismatched labels fail. No values are inferred from the launcher.
No background hooks choose stages or scan targets.

The recorder preserves reviewed canonical paths under pipeline, knowledge,
ops, evaluation, and tools byte for byte, up to 512 characters. Free text still
uses redaction. Local IDs retain the previous 200-character limit/redaction.
Optional assessment IDs are validated separately, not redacted into unusable
opaque strings. URLs, headers, traffic, and secrets remain prohibited.
Recorder context remains schema v1; the optional labels are backward-compatible
metadata, not a second assessment or findings database.

Unit validation:

```sh
python3 -m unittest evaluation.test_stage_outputs evaluation.test_run_record
```

These tests use temporary fake files only. They do not execute providers,
networks, scans, tunnels, containers, CI, or live integration.
