---
type: decision
tags: [observability, development, evidence]
updated: 2026-11-05
source: user authorization relayed by project coordinator
---
# Development-only run observability MVP

The user requested evidence that lets humans reconstruct the scanner's actions
and evaluations. The user confirmed the branch limit:
"but that in dev, and in test and main it may be that it does not have it for now" (translated from Spanish).

The authorized implementation is local code, instructions, and offline unit
tests in the existing dev checkout. There is no promotion to test or main.
No scan, target request, tunnel, token, deployment, Git publication, or merge
is authorized by this decision.

The approved capabilities are `tools/run_record.py` and `tools/observe.sh`.
They use the Python standard library and fixed shell hooks. The launcher creates
a run ID and propagates context to the hosted provider. Agent decisions remain
in prompts and stage contracts. No scheduler or local tool dispatcher is added.

Records contain concise observable summaries, stage/time/run metadata,
sanitized parameters, approved-scope references, separate owner decision
references, evidence metadata, outcomes, errors, and limits.
They never intentionally contain private reasoning, raw traffic, secrets,
credentials, personal data, or whole request/response bodies.

Only reviewed summaries and local references are permitted input. Redaction
patterns are defence in depth, not a complete personal-data detector.
HTTP fragments retain only method or numeric status. Files remain local and
ignored by Git. Owner approval defaults to pending; an event is not permission.

Automatic coverage is limited to provider lifecycle, fixed local chat request
metadata, recon start/exit, and post-confirmation connect/token entry hooks.
Other actions and results need explicit agent append events. No tool output
is captured. Local chat still has no tool execution. These records are neither
tamper-proof auditing nor proof of scanner coverage.

Related: [[../../tools/run-records.md]] [[../../CONTEXT.md]]
