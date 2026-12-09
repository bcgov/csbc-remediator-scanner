---
type: decision
tags: [tools, toolbox, containers, image, acceptance]
updated: 2026-12-04
status: accepted
tool: semgrep_src
image_digest: sha256:30e6afa99ebd8e7b4115d4904898108eb4bf77025819e9263f09cf14e6f6e549
accepted_by: Repository maintainer
accepted_at: 2026-12-04
source: proposed by copilot-T-305 (csbc-zad); the director accepts by setting status: accepted and accepted_by
---
# Accept the Semgrep 1.95.0 image for semgrep_src

Proposed. The image gate keeps refusing this tool until `status: accepted` and `accepted_by` are set.

### Image

- Upstream: `semgrep/semgrep:1.95.0`
- Digest: `sha256:30e6afa99ebd8e7b4115d4904898108eb4bf77025819e9263f09cf14e6f6e549` (same as config/tools.json)
- Licence: LGPL-2.1 (engine); local rules in ops/tools-data/semgrep-rules

### What it holds and what it may touch

- local rules and source read-only; metrics off, no network.
- Run through the capability scan_tool modes: semgrep_example_src; limits are the catalog limits in `config/tools.json`.

### Not approved by this record

It accepts one image. It does not approve a target, a scan or a merge. Each run needs its own approval, and
`enabled_default` stays false until the director turns the tool on.
