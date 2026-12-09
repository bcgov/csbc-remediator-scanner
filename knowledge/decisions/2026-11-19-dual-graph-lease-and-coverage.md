---
type: decision
tags: [runtime, graph, lease, coverage, schema]
updated: 2026-11-19
source: explicit user request in the current development conversation
---
# Add begin and digest nodes, a relation enum, a heartbeat lease, and anchor coverage

The owner explicitly asked for the dual graph with begin and digest
nodes, a closed relation enum, a heartbeat lease, and anchor-based coverage.
This records that development choice. It does not approve a target, a model
request, an assessment, publication, or a merge.

## Decision

- Node kinds are `begin`, `goal`, `intent`, `fact`, `finding`, `hint`, `digest`.
  `begin` is the task root and `spawns` the goal. A deterministic `digest` closes
  each planning round from measured write-back and is `derived_from` its facts.
- Edge relations are `spawns`, `derived_from`, `yields`, `proves`, `covers`.
  Old `supports` and `evaluates` map to `proves`. Old `guides` becomes a
  `begin spawns hint` edge. Asset-to-asset relations stay free text, 1-40 characters.
- A claimed intent holds a 30-second lease, refreshed by a heartbeat. When the
  lease expires, the intent and task become `interrupted`, the claim token is
  cleared, and a late write-back is refused. Ambiguous work is still never replayed.
- Coverage is computed from anchors: completed intents of the task anchored to
  each asset of its application. The Main Agent plans for uncovered assets first
  and deduplicates by (tool, set of anchored assets).

## Consequences

- Database version 2. A version 1 database migrates in one transaction; any
  other version fails closed.
- Safety rules are unchanged: synthetic fixtures only, `00_discover` only, token
  auth, bounded payloads, SHA-256 evidence, no model prose as a verdict.
- A digest is a record of measured counts. It is not a verdict or acceptance.

Related: [[2026-11-18-dual-graph-runtime.md]]
