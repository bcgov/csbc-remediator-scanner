---
type: decision
tags: [tools, toolbox, containers, image, acceptance]
updated: 2026-12-04
status: accepted
tool: nuclei_templates
image_digest: sha256:582d5546902e67052097cb2d07296c642d50a1afc5e44623cb038845df9a32eb
accepted_by: Repository maintainer
accepted_at: 2026-12-04
source: proposed by copilot-T-305 (csbc-zad); the director accepts by setting status: accepted and accepted_by
---
# Accept the nuclei v3.11.1 image for nuclei_templates

Proposed. The image gate keeps refusing this tool until `status: accepted` and `accepted_by` are set.

### Image

- Upstream: `projectdiscovery/nuclei:v3.11.1`
- Digest: `sha256:582d5546902e67052097cb2d07296c642d50a1afc5e44623cb038845df9a32eb` (same as config/tools.json)
- Licence: MIT

### What it holds and what it may touch

- templates read-only from ops/tools-data/nuclei-templates; web scan of the approved app only (oc tunnel or lab).
- Run through the capability scan_tool modes: nuclei_exposures; limits are the catalog limits in `config/tools.json`.

### Not approved by this record

It accepts one image. It does not approve a target, a scan or a merge. Each run needs its own approval, and
`enabled_default` stays false until the director turns the tool on.
