---
type: decision
tags: [tools, live-poc, docker]
updated: 2026-10-28
source: user confirmation
---
# Approve docker/docker compose as a capability, for live-poc only

The owner confirmed on 2026-10-28: this agent may use `docker`
and `docker compose` to build and run a finding's `tools/live-poc/<app>/`
harness — throwaway containers on `localhost`, built from the target app's
own public source, never a BC Gov system.

Ported from `tier2-v3-pilot` (`reports/poc-live/example-api/`), where the same
harness already confirmed VULN-001 live.

Related: [[../index.md]]
