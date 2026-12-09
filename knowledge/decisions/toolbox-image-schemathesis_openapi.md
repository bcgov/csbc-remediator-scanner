---
type: decision
tags: [tools, toolbox, containers, image, acceptance]
updated: 2026-12-04
status: accepted
tool: schemathesis_openapi
image_digest: sha256:1d25affc81d9ba08d6a6720ec645d6b95722b510d6ca69ff4395ef146d3270fe
accepted_by: Repository maintainer
accepted_at: 2026-12-04
source: proposed by copilot-T-305 (csbc-zad); the director accepts by setting status: accepted and accepted_by
---
# Accept the Schemathesis 4.34.4 image for schemathesis_openapi

Proposed. The image gate keeps refusing this tool until `status: accepted` and `accepted_by` are set.

### Image

- Upstream: `schemathesis/schemathesis:v4.34.4`
- Digest: `sha256:1d25affc81d9ba08d6a6720ec645d6b95722b510d6ca69ff4395ef146d3270fe` (same as config/tools.json)
- Licence: MIT

### What it holds and what it may touch

- no mounts; sends API requests to the approved app only, 5 req/s, 300 requests; the catalog template does not pin the HTTP method, so it can send non-GET calls: owner must decide.
- Run through the capability scan_tool modes: schemathesis_anon, schemathesis_lab_login; limits are the catalog limits in `config/tools.json`.

### Not approved by this record

It accepts one image. It does not approve a target, a scan or a merge. Each run needs its own approval, and
`enabled_default` stays false until the director turns the tool on.
