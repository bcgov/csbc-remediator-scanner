# Development run records

This MVP exists in the `dev` checkout only. Do not promote it to `test` or
`main` as part of this work. It records observations. It does not choose,
schedule, skip, or advance stages. It grants no target or action permission.

The [bounded execution core](engine.md) now uses this recorder for fail-closed
preflight checks. Connect/token entry points require complete run context,
an explicit assessment stage and target/scope references. They stop if these
checks or the required record write fail. Reference presence is not approval.

## What is recorded

`agentic.py` creates `ops/runs/<run-id>/` after provider selection and runtime
instruction checks. Normal startup shows a welcome and loading status, not the
instruction block or run paths. A provider failure prints the local event-log
reference. Each run has:

- `context.json`: schema version, random run ID, UTC creation time, provider,
  unset target/scope references, and pending owner approval.
- `events.jsonl`: one structured JSON object per event. Each object has the
  run ID, UTC timestamp, stage, kind, status, tool/script, concise summary,
  sanitized parameters, target/scope references, separate owner approval,
  evidence references/metadata, limits, and error summary.

Context is an initial snapshot, not an authorization record. The current scope
comes from the referenced approved record in each event. Use reviewed local IDs
or relative paths, not live URLs, identities, names, credentials, or query strings.
Store the exact approved target and scope in the existing stage evidence.
Link that record. Do not duplicate its sensitive contents here.

The launcher run ID is not the assessment run ID. New stage artifacts use
the separate app/run/revision binding in [stage-outputs.md](stage-outputs.md).
An optional `assessment` object has `app_id`, `assessment_run_id`, and `context`
(the exact discovery brief path). The recorder checks label shape and path
identity only. It does not read the brief, verify scope, or accept a stage.
Existing events without this object keep their previous behavior.
Instrumented scripts can inherit `CSBC_APP_ID`,
`CSBC_ASSESSMENT_RUN_ID`, and `CSBC_ASSESSMENT_CONTEXT` together.
Missing or inconsistent labels fail explicitly; no assessment is inferred
from the launcher context.

Decision events state the selected action and a short observable reason.
Do not record private reasoning, chain-of-thought, conversation transcripts,
hidden prompts, or intermediate deliberation. Use `action` for an agent-reported
action and `tool` for an instrumented script event. These are reports, not proof
that a scanner confirmed a vulnerability. Link the evidence and its limits.

## Agent procedure

1. Follow `CONTEXT.md` and the current stage. Check all existing permission gates.
2. Record the session-autonomy opt-in once as a concise `decision` event with
   `stage=launcher`, `status=completed`, and `owner_approval.status=pending`.
   Its summary states only whether the user enabled autonomous-assistance mode.
   Its limits state that this is not target, check, or owner authorization.
   Do not record the welcome transcript. If this provider cannot write events,
   state that structured recording is unavailable.
3. Read the launcher run ID and directory from `CSBC_RUN_ID` and
   `CSBC_RUN_DIR`, or from the launcher startup instructions. If there is no
   context, state that structured run coverage is unavailable. Do not invent it.
4. Before a capability call, append a concise reviewed decision/action event.
   Record the approved target/scope references. Set `owner_approval.status` to
   `pending` unless an explicit owner decision has a source reference.
5. Pass `CSBC_STAGE`, `CSBC_TARGET_REF`, and `CSBC_SCOPE_REF` to
   instrumented scripts. These values label observations; they grant no permission.
6. After the call, append its outcome, evidence references, limits, and any error.
   Record blocked and not-tested actions honestly. Never call an attempt a success.
7. Link the run and relevant events from the existing stage output/summary and
   the run-log record. Keep findings and durable decisions in `knowledge/`.

When a technique is generated because reviewed Knowledge has no suitable entry,
record that it is `agent-generated, unreviewed`, whether the proposed check was
approved, and its result or `not tested` status. Link the sanitized report and
candidate evidence. Do not store raw traffic or secrets. Do not write it into
active Knowledge. A knowledge-only PR is proposed work, not an accepted recipe,
owner approval, or permission to rerun it.

Use the append capability with one reviewed JSON object on stdin:

```sh
python3 tools/run_record.py append --run-dir "$CSBC_RUN_DIR" <<'JSON'
{
  "kind": "decision",
  "stage": "00_discover",
  "status": "blocked",
  "tool": "agent",
  "summary": "Active test awaits a separate exact permission.",
  "target_ref": "target-01",
  "scope_ref": "scope-01",
  "parameters": {"method": "GET", "request_limit": 1},
  "owner_approval": {"status": "pending"},
  "evidence": [{"reference": "pipeline/output/scope-01.md"}],
  "limits": "No active test was run.",
  "error": ""
}
JSON
```

The example is inert. It does not authorize or execute a request.
`kind` is `decision`, `action`, `tool`, or `lifecycle`. `stage` is `launcher`
or a stage name from `00_discover` through `07_report`. `status` is `started`,
`completed`, `failed`, `blocked`, `not-tested`, or `partial`. A completed action
does not mean its stage is complete, accepted, or fixed.

Owner approval is a separate claim with a source. `approved` and `rejected`
require a local `reference`. The recorder does not verify who wrote that source
or enforce authorization. Never infer approval from a script confirmation,
provider exit, an earlier run, or a completed event.

## Pre-merge verification record

Keep the verifier's machine-readable result as a separate JSON artifact. Do not
flatten it into an event summary or replace it with a Markdown-only report.
Garage may publish the byte-identical JSON as a PR check artifact. Stage 05
stores three local files under
`pipeline/05_patch/output/<app>/<assessment-run>/findings/<finding-id>/<revision>/evidence/`:
`premerge-baseline-result.json`, `premerge-candidate-result.json`, and
`premerge-verification.json`.

The pair result identifies the app, assessment run, finding, reviewed recipe
and digest, baseline and candidate revisions, verifier/container and fixture
digests, each run's result file, digest and status, a comparison status, and
limitations. Use `confirmed`, `not_reproduced`, `blocked`, or `inconclusive`
for each verifier result. The comparison status is `candidate_not_reproduced`
only when the baseline is `confirmed` and the candidate is `not_reproduced`;
`candidate_still_reproduces` when both reproduce; otherwise use `inconclusive`.
This is comparison evidence, not a final `fixed` verdict. Never infer success
from a verifier exit code alone.

Use [the JSON Schema](premerge-pair-result.schema.json) with schema ID
`csbc.premerge-pair-result/v1`:

```json
{
  "schema": "csbc.premerge-pair-result/v1",
  "assessment": {
    "app_id": "sample-app",
    "assessment_run_id": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "finding_id": "VULN-001"
  },
  "recipe": {
    "reference": "knowledge/apps/sample-app/recipes/recipe-01.md",
    "sha256": "<64 lowercase hex characters>"
  },
  "verifier_image_sha256": "<64 lowercase hex characters>",
  "fixture_sha256": "<64 lowercase hex characters>",
  "baseline": {
    "revision": "<40 lowercase hex characters>",
    "result_file": "premerge-baseline-result.json",
    "sha256": "<64 lowercase hex characters>",
    "status": "confirmed"
  },
  "candidate": {
    "revision": "<40 lowercase hex characters>",
    "result_file": "premerge-candidate-result.json",
    "sha256": "<64 lowercase hex characters>",
    "status": "not_reproduced"
  },
  "comparison": "candidate_not_reproduced",
  "limitations": ["Synthetic fixture only."]
}
```

This is an inert shape example, not authorization or a test result. The two
referenced result files retain the verifier's complete machine-readable output
and preserve baseline and candidate outputs separately.

Append one `kind=tool`, `stage=05_patch` event for the pair execution. Use
`status=completed` only when the verifier produced the complete artifacts;
`completed` describes execution, not a fixed finding. Put each artifact's exact
local path, SHA-256, and byte count in `evidence`. Keep both per-revision results
byte-for-byte intact. Link the same digests in the patch handoff. Do not store
raw traffic, secrets, or unredacted target data.

The current recorder only stores an approval status and source reference. It
does not authenticate the approver or verify a signature. A supplied approval
JSON is not proof of identity. Do not enable unattended target checks until a
trusted coordinator authenticates the grant and the verifier checks its
signature, expiry, repository, revisions, recipe, and exact scope. Keep
unattended approvals disabled until then.

## Explicit stage lifecycle hooks

Source `tools/stage-hooks.sh` to define `stage_enter` and `stage_exit`.
Sourcing the file records nothing and runs no stage. The caller chooses the
stage under the existing workflow contract. Check permissions before entry.
Use these hooks only in this development checkout.

Both functions require `CSBC_RUN_DIR` and `CSBC_RUN_ID` from the
launcher. The recorder checks that they identify the same local run.
Each call takes an explicit stage name from `00_discover` through `07_report`.
`stage_enter` records `started`. `stage_exit` requires `completed`, `failed`,
or `blocked`. Both accept up to eight reviewed local evidence references.

The following commands show manual calls, not a stage runner. The exit example
reports a blocker; it does not run an assessment or authorize a target action.

```sh
source tools/stage-hooks.sh
stage_enter 00_discover scope-01 || exit 1
stage_exit 00_discover blocked scope-01 || exit 1
```

The existing recorder also exposes the same bounded capability:

```sh
python3 tools/run_record.py stage 00_discover blocked scope-01
```

Records have `kind=lifecycle`, the explicit stage and status, a fixed summary,
and `parameters.action=stage_enter` or `stage_exit`. They inherit reviewed
target/scope references and optional assessment labels as script records do.
`owner_approval.status` always stays `pending`. Evidence paths are recorded,
not opened. No command arguments, output, environment dumps, or secrets are
captured. The only forwarded arguments are the stage, status, and reviewed
evidence references.

These hooks observe caller-reported states. They do not verify readiness,
enforce order, accept an output, or trigger a transition. A completed exit
does not prove the stage succeeded. `07_report` still requires the owner's
acceptance of `06_recheck`; the hook does not check or grant that acceptance.
No gate checker or automatic call-site instrumentation is included.

Missing context, invalid stage/status/references, inconsistent assessment
labels, and write failures return nonzero without echoing payload contents.
Stop before further actions when a hook fails. In a shell caller, use an
explicit failure branch such as `|| exit 1`; the helper does not terminate
the shell itself. Outside the launcher, coverage is unavailable, not silently
successful.

## Data limits

Never submit secrets, tokens, cookies, Authorization values, personal data, raw
request/response bodies, or whole traffic captures. Review summaries before
submission. Pattern redaction is defence in depth, not a general personal-data
detector. It cannot recognize every name or an arbitrary short secret.

The recorder rejects unknown top-level fields. Parameters accept only `method`,
`timeout_seconds`, `request_limit`, `attempt`, `mode`, `action`, and `route_ref`.
Methods use a fixed HTTP-method list. Numeric values are non-negative integers
up to 1,000,000. The other values are reviewed local identifiers. Unknown or
sensitive parameter names/values are omitted with an explicit marker.

Text fields are at most 256 characters after redaction. Reviewed canonical
paths under pipeline, knowledge, ops, evaluation, and tools are preserved
byte for byte, up to 512 characters. Other local IDs retain the 200-character
limit and redaction. An event has at most eight evidence entries. Evidence contains
only a relative reference, optional SHA-256, and optional byte count. The recorder
does not open, hash, validate, or copy evidence contents.

Optional `request_fragment` and `response_fragment` accept reviewed structured
HTTP metadata. Legacy text input still retains only method or numeric status.
Structured fragments retain method/status, a fixed HTTP version, and closed-
vocabulary header values. They never retain routes, query strings, reason text,
or body content. Even a small JSON body with plausible keys is omitted.
Do not pipe live traffic to the recorder or submit credentials for redaction.

The header allowlist is Content-Type, Content-Encoding,
X-Content-Type-Options, X-Frame-Options, and Referrer-Policy. Each accepts only
the fixed protocol values defined in `tools/run_record.py`. Content-Type
parameters are omitted. Authorization, cookies, tokens, Location, Server, CORS
origins, custom headers, unknown names, and uncertain values are omitted.
Duplicate case-insensitive names are omitted rather than selecting a value.
Control characters, Unicode lookalikes, and oversized values are omitted.
No omitted names or values are echoed. An `omitted: true` marker records the
coverage limit without leaking content.

Fragments accept at most 16 input fields and 32 headers. Header names are at
most 64 characters; considered values are at most 256 characters. Persisted
fragments are at most 2,048 bytes. These are upper bounds, not content-capture
budgets. There is no generic safe body redactor, so bodies remain omitted.
The existing `redact()` defence still applies to summaries, limits, and errors.

Optional `exchange` metadata contains a random 32-character lowercase hexadecimal
`id` and `phase` (`request`, `response`, or `transport-error`). This ID correlates
the caller's request/response events; it is not an assessment or approval ID.
Optional measured `duration_ms`, `request_bytes`, `response_bytes`, and `attempt`
are integers from 0 through 1,000,000,000. Do not estimate missing measurements.
Optional `error_class` is timeout, dns, tls, connection, protocol, or
not-classified, and is allowed only for transport-error. Never put exception
values, hostnames, or error bodies into this field.

## Explicit HTTP observation hook

`RunRecord.append_http(event)` and the `http` CLI subcommand record metadata
only. They never execute a request or inspect an application. The existing
`observe.sh` exposes `observe_http` for an already-approved caller to submit a
reviewed JSON event on stdin. It requires both launcher run directory and ID.
No argument array, command output, environment dump, raw prompt, or traffic
stream is captured. No connection/token/health call is instrumented automatically
by this hook. Callers must explicitly add it around each approved action.

An inert response example:

```sh
python3 tools/run_record.py http --run-dir "$CSBC_RUN_DIR" --run-id "$CSBC_RUN_ID" <<'JSON'
{
  "kind": "tool",
  "stage": "00_discover",
  "status": "completed",
  "tool": "http-observer",
  "summary": "Reviewed response metadata; no body retained.",
  "target_ref": "target-01",
  "scope_ref": "scope-01",
  "exchange": {
    "id": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "phase": "response",
    "duration_ms": 12,
    "response_bytes": 256,
    "attempt": 1
  },
  "response_fragment": {
    "status": 401,
    "version": "1.1",
    "headers": {"Content-Type": "application/json", "X-Content-Type-Options": "nosniff"}
  },
  "owner_approval": {"status": "pending"},
  "limits": "Inert example; no target request was executed."
}
JSON
```

Replace the example ID with a random exchange ID for an actual observation.
Use the same ID for its request, response, or transport-error observations.
Request phase requires a started event and structured request fragment.
Response phase requires a completed event and structured response fragment.
Transport-error requires failed status and cannot include an HTTP response.
A completed HTTP observation with status 401 or 500 means the response was
observed; it does not mean authentication, a check, or the assessment succeeded.
The event can include existing app/run assessment labels and approved evidence
references. Their presence does not validate scope, acceptance, or evidence.
Invalid metadata or logging failure is explicit and nonzero. Stop before
further target actions. Do not keep retrying a request after a recorder failure.

CLI input is capped at 65,536 characters. Each serialized record is capped at
8,192 bytes. Files use private permissions and one append write per record.
Symlink run directories and record files are rejected. Write and validation
failures are explicit and nonzero. Stop before further actions when logging
fails. A failed or interrupted write can leave an incomplete local run; do not
treat it as complete evidence. There is no automatic upload, retention cleanup,
tamper-proof audit trail, or cross-host aggregation.

`ops/runs/` is ignored by Git. Local records are not an approval to publish.
Review and redact evidence separately before any explicitly authorized sharing.

## Actual coverage

| Surface | Automatic record | Not covered |
|---|---|---|
| Launcher | Provider session start/exit/error and propagated hosted run environment | Stage completion, tool dispatch, target approval |
| Local chat | Fixed model-request start/completion/failure metadata | Prompts, answers, endpoint/model configuration, tools or scans; this provider still has no tool dispatcher |
| `tools/recon.sh` | Script start and normal/failed exit, when it inherits a run context | Host identity/output and individual commands |
| `tools/connect.sh` | `up` preflight after interactive confirmation; rechecked before each readiness request and tunnel attempt/reconnect | Completion, request/response data, full worker lifecycle, `status` and `down` |
| `tools/get-token.sh` | Preflight after interactive confirmation; rechecked before each mint/refresh | Token values, client/identity details, mint outcomes, response data and cleanup |
| Other tool calls | Only the agent's explicit append events | Automatic interception, including tools called outside this launcher |
| HTTP observation hook | Explicit caller-reported exchange phase, measurements, protocol and allowlisted headers | Automatic network interception, routes, bodies, credentials, target authorization, complete scanner coverage |
| Stage lifecycle hooks | Explicit caller-reported stage entry/exit and evidence references | Automatic stage coverage, readiness checks, order enforcement, acceptance, transitions |

Standalone read-only recon stays available without a run context. Connect/token
actions do not: missing or partial context fails before target actions. A
record failure also stops readiness retries, tunnel reconnects and token watch
refreshes. Owned-worker cleanup stays available if the recorder is broken.
The fixed hooks never pass arguments, environment dumps, stdout or stderr to
the recorder. They keep owner acceptance pending. Entry and per-attempt checks
can create multiple preflight events; do not count these as measured requests.
For uninstrumented calls and connect/token outcomes, the agent must append
results and evidence explicitly. A missing event means missing coverage, not
that an action did not occur. This MVP is not complete execution telemetry.

## Offline validation

```sh
python3 -m unittest evaluation.test_http_observability evaluation.test_run_record evaluation.test_launcher
```

Units cover run creation, append shape, UTC identity, private files, redaction,
legacy protocol-only and structured allowlisted fragments, exchange metadata,
limits, owner/source separation, explicit write errors,
and mocked provider propagation. They do not execute scans, networks, tunnels,
token minting, or live script integration. Static hook checks are not runtime
enforcement or proof of end-to-end coverage.
