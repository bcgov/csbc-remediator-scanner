---
type: decision
tags: [tools, control-center, dashboard]
updated: 2026-10-29
source: user confirmation
---
# Approve a local static-HTML "Agent Control Center" dashboard tool

The owner confirmed on 2026-10-29: this agent may add
`apps/control-center/generate.mjs`, a zero-dependency Node script (Node
built-ins only — no npm packages, no network calls) that reads
`ops/run-log.md`, `governance/change-log.md`, and `knowledge/apps/<app>/index.md`
and writes a single static HTML file (`ops/dashboard.html`) for local viewing
in a browser. No server, no new runtime dependency beyond Node itself
(already in use for `tokenwatch`).

Inspired by the "Five-Layer Agent Architecture" slide deck's "Agent Control
Center" concept (Mission Control, Knowledge Health, Governance Metrics), and
by the documented gap in `ops/README.md` ("What is not tracked yet" —
"A dashboard view. Today this layer is one file, read by a human.").

The dashboard only surfaces metrics those three files already track. It does
not add a new metric, per `ops/README.md`'s rule ("Do not report a metric
this folder cannot measure today").

Related: [[../index.md]]
