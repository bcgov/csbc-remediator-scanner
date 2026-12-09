# reference assessment Engine: first execution slice

`engine.py` is a small, provider-independent execution core. It uses Python
standard-library types. It adds no server, scheduler, model or third-party tool.

The five layers stay unchanged:

| Layer | Responsibility |
|---|---|
| Identity | Agent role and operating instructions |
| Capabilities | Execution adapters, the bounded engine and its hooks |
| Workflow | Stage contracts in `pipeline/`; the agent selects the stage |
| Knowledge | App facts, findings, reviewed recipes, lessons and decisions |
| Governance | Human authority, allowed scope and required approvals |

Operations records execution metadata across these layers. The Control Center
is a derived read-only view. Neither is another workflow authority.

## Core contract

`Invocation` names a known capability, its explicitly selected stage and local
target/scope references. Optional assessment labels retain app/run identity.
`Engine` uses the existing `RunRecord` for validated, private local events.

- `start(call)` validates the invocation, runs registered before-hooks and
  persists a `started` event before returning control to the caller.
- `execute(call, action)` performs one code-owned callable after `start`.
  It runs registered after-hooks on a normal return and records the outcome.
- A hook must return the Boolean `True`. `False`, `None`, another value or an
  exception stops continuation. Hooks are code-owned callbacks. No plugin,
  configuration file, prompt or external hook is loaded automatically.
- An unknown capability or stage is blocked. Connect/token calls also require
  an assessment stage and explicit target/scope references. The recorder checks
  reference syntax, run identity, optional assessment binding and file safety.
- Missing context or a failed event write prevents the next protected action.
  An operation error propagates and records `failed`. A failed completion
  record or after-hook does not return a success result to the caller.

Do not pass arguments, prompts, model output, HTTP bodies or exception payloads
to the recorder. Owner approval stays `pending` in engine events.
`completed` reports execution only, not a passed test or an accepted assessment.

An after-hook cannot undo an action that has already occurred. The engine is
synchronous. It does not sandbox or impose a hard deadline on arbitrary Python
callbacks. The concrete HTTP/tunnel adapters retain their existing limits.

## Actual integration

| Boundary | Integration |
|---|---|
| Local chat request | `agentic.py` uses `Engine.execute`; no request without a writable run record |
| Connectivity `up` | Existing interactive confirmation, then `Engine.start` through `observe_script` before target actions or sandbox state |
| Readiness HTTP request | Rechecks the execution context and recording before each request |
| Tunnel attempt/reconnect | Rechecks before each child command; a control failure stops retries |
| Token setup and each mint/refresh | Rechecks before setup and each request; control failure stops watch mode without another retry |
| Read-only host recon | Uses the engine when a run context exists; standalone read-only recon remains available |

`connect.sh status` stays local and read-only. `connect.sh down` retains its
owned-PID checks and does not require the recorder. A broken log must not stop
an operator from shutting down an already-owned tunnel.

Before-hooks and after-hooks are an extension API in this slice. No extra
callbacks are installed by default. Mandatory validation and recording remain
in the engine regardless of the callback lists.

## Explicit limits

Target/scope references are labels, not authenticated owner authorization.
The engine does not read or authenticate an approval, compare the live route
with its approved scope, or accept an owner decision. Keep all existing human
gates. Signed unattended authorization remains unimplemented and disabled.

The capability names are a closed metadata vocabulary, not a secure dispatcher.
Only trusted repository code supplies the callable. No arbitrary command,
remote agent, tool installation or UI action can be dispatched through this API.
Other commands run directly by the hosted provider do not automatically pass
through this engine. A generic protected tool dispatcher is not implemented.

Shell helpers use the preflight API. They do not use `execute` to record full
outcomes. A preflight event does not prove that the following request happened,
succeeded or completed. Link reviewed outcomes from the stage report.

This core does not select, reorder, advance or resume workflow stages.
It does not inject lessons or change active Knowledge. The Control Center can
display optional asset/lesson indexes read-only; a separate proposal covers
these views. This engine does not depend on that proposal, select or activate
lessons, verify review claims or change engine behavior.

Garage's experimental verifier in PR #2 is not connected to this core. A future
code-owned adapter must preserve its per-request controls and validate its
sanitized result contract. Keep execution status separate from the check
outcome. Authenticated approval and independent network enforcement remain
separate requirements. No Garage result import is enabled by the dashboard.

## Deferred OC integration authorization

OC integration details are deferred at the user's request. Reserve the fields
below for a later run-specific scope review. This table is a planning placeholder,
not runtime configuration, a human decision or permission to contact a target.
Keep the actual scope and decision sources in that run's Stage 00 brief.

| Field | Pending value |
|---|---|
| Integration gate | Pending; no live integration enabled by this work |
| Assessment run and check IDs | To be supplied |
| Exact cluster, namespace, service and route | To be supplied |
| Named owner, human authorizer and current decision source | To be supplied |
| Permitted data and identity references; no secrets | To be supplied |
| Per-check methods, paths and query allowlist | To be supplied |
| Aggregate and per-check request/time limits, timeout and expiry | To be supplied |
| Stop conditions | To be supplied |
| Separate active-test, tunnel or token approval, when required | To be supplied |

Filling in this table does not enable execution. It does not implement signed
authorization. Local fake-based checks do not need a connection to OC.

## Local checks

```sh
python3 -m unittest evaluation.test_launcher evaluation.test_run_record evaluation.test_http_observability evaluation.test_stage_outputs
bash test/tools/test_connect.sh
bash test/tools/test_get_token.sh
```

The shell suites use fake commands and synthetic credentials. They do not
contact a target, cluster, Docker daemon or token issuer.
Python regression cases also check hook decisions on repeated execution,
recording failures between calls, and denied or failed post-execution hooks.
