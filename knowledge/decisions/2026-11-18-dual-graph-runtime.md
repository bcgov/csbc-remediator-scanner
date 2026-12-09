---
type: decision
tags: [runtime, architecture, nextjs, dependencies]
updated: 2026-11-18
source: explicit user request in the current development conversation
---
# Build a dual-graph runtime, not only an execution kernel

The owner explicitly requested the asset and exploration graphs,
the event-driven Engine loop, Next.js UI, HTTP API, and Main Agent shown in
the local reference diagrams. This records that development choice. It does not
approve a target, a model request, an assessment, publication, or a merge.

Use Next.js and its required React and React DOM runtime dependencies for
the requested UI. Record resolved versions in its lockfile. Do not add a
graph library, database service, model SDK, or other direct dependency.
Use Python and Node standard libraries for the first local vertical slice.
Learn from the reference architecture; do not copy any AGPL implementation.

Keep one Main Agent. The planner is a responsibility of that agent. A
capability worker is code, not another autonomous agent. The existing
`tools/engine.py` remains the execution boundary inside the broader runtime.
Five layers remain logical responsibilities, with Operations transversal.

The first slice uses synthetic fixtures in the explicitly selected
`00_discover` context. It has no application-request, shell, credential,
remediation, or live Garage adapter. A selected model provider may propose
only the same closed fixture capabilities. It cannot change a stage.

SQLite stores private task state, candidate asset observations, exploration
nodes, anchors, and synthetic evidence under Operations. These are not
active Knowledge or accepted pipeline outputs. Existing reviewed files
remain authoritative. Any future promotion needs the established review
and exact evidence/handoff contracts.

Keep the existing static Control Center read-only. The new interface controls
only its isolated runtime tasks. All new interface text and documentation
must be English and retain the BC skin. Preserve prior work and archive
superseded deliverables instead of deleting them.

Related: [[../index.md]]
