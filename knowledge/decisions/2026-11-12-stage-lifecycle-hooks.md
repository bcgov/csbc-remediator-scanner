---
type: decision
tags: [observability, development, workflow]
updated: 2026-11-12
source: explicit user approval in the local development conversation
---
# Explicit stage lifecycle hooks

The user approved the proposed stage entry and exit hooks, explicit error
handling, and offline tests: "vamos perro, esta perfecto!".

The scope is this local `dev` checkout. Extend `tools/run_record.py` and add
`tools/stage-hooks.sh`. Use Python standard-library code and Bash only.
No promotion to `test` or `main`, publication, or merge is authorized.
The proposed read-only gate checker remains outside this implementation.

Operations owns the records. Workflow still owns stages 00 through 07.
The agent explicitly selects the current stage and invokes each hook.
The hooks record entry or exit metadata and reviewed evidence references.
They never execute a capability, schedule work, choose a stage, or advance it.
They do not read evidence contents or verify stage readiness.

Owner approval remains pending. A completed exit is a caller-reported state,
not technical verification, human acceptance, or permission for the next action.
Missing run context, invalid input, and write errors return nonzero.
The caller must stop before further actions when a hook fails.
No target requests, scans, credentials, infrastructure actions, or automatic
instrumentation are authorized. Records stay local under ignored `ops/runs/`.

Related: [Run records](../../tools/run-records.md)
