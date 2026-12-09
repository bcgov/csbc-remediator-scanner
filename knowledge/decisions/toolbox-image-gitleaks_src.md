---
type: decision
tags: [tools, toolbox, containers, image, acceptance]
updated: 2026-12-04
status: accepted
tool: gitleaks_src
image_digest: sha256:0e99e8821643ea5b235718642b93bb32486af9c8162c8b8731f7cbdc951a7f46
accepted_by: Repository maintainer
accepted_at: 2026-12-04
source: proposed by copilot-T-305 (csbc-zad); the director accepts by setting status: accepted and accepted_by
---
# Accept the Gitleaks 8.21.2 image for gitleaks_src

Proposed. The image gate keeps refusing this tool until `status: accepted` and `accepted_by` are set.

### Image

- Upstream: `zricethezav/gitleaks:v8.21.2`
- Digest: `sha256:0e99e8821643ea5b235718642b93bb32486af9c8162c8b8731f7cbdc951a7f46` (same as config/tools.json)
- Licence: MIT

### What it holds and what it may touch

- source read-only; findings are redacted (path, line, rule only); no network.
- Run through the capability scan_tool modes: gitleaks_example_src; limits are the catalog limits in `config/tools.json`.

### Not approved by this record

It accepts one image. It does not approve a target, a scan or a merge. Each run needs its own approval, and
`enabled_default` stays false until the director turns the tool on.
