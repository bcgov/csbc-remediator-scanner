---
type: decision
tags: [tools, toolbox, containers, image, acceptance]
updated: 2026-12-04
status: accepted
tool: osv_scanner_src
image_digest: sha256:239d47ec1a70af430c3cd57524d18e8b2d2dc2f28869384217b64f409ab6650a
accepted_by: Repository maintainer
accepted_at: 2026-12-04
source: proposed by copilot-T-305 (csbc-zad); the director accepts by setting status: accepted and accepted_by
---
# Accept the OSV-Scanner 1.9.2 image for osv_scanner_src

Proposed. The image gate keeps refusing this tool until `status: accepted` and `accepted_by` are set.

### Image

- Upstream: `ghcr.io/google/osv-scanner:v1.9.2`
- Digest: `sha256:239d47ec1a70af430c3cd57524d18e8b2d2dc2f28869384217b64f409ab6650a` (same as config/tools.json)
- Licence: Apache-2.0

### What it holds and what it may touch

- offline OSV db read-only from ops/tools-data/osv-db plus source read-only (OSV_SCANNER_LOCAL_DB_CACHE_DIRECTORY=/osv-db); no network.
- Run through the capability scan_tool modes: osv_example_src; limits are the catalog limits in `config/tools.json`.

### Not approved by this record

It accepts one image. It does not approve a target, a scan or a merge. Each run needs its own approval, and
`enabled_default` stays false until the director turns the tool on.
