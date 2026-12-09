---
type: decision-template
tags: [tools, toolbox, containers, image, acceptance]
updated: 2026-11-19
status: template
tool: TOOL_ID
image_digest: sha256:REPLACE_WITH_64_HEX_CHARACTERS
accepted_by: OWNER_NAME
source: explicit owner decision in the current conversation
---
# Toolbox image acceptance template

This file is a template. It is never an acceptance. The image gate
(`tools/toolbox/gate.py`) does not read this file: it reads only
`knowledge/decisions/toolbox-image-<tool>.md`, and only when that record has
`status: accepted`.

## How to use it

1. Copy this file to `knowledge/decisions/toolbox-image-<tool>.md`. Use the
   catalog tool ID from `config/tools.json` (for example
   `toolbox-image-nmap_connect_scan.md`).
2. In the copy, set the front matter:
   - `type: decision`
   - `status: accepted`
   - `tool:` the catalog tool ID (same as in the file name)
   - `image_digest:` the digest that `docker buildx imagetools inspect` printed
     (`sha256:` and 64 lower-case hex characters)
   - `accepted_by:` the owner name or label (not a secret, not empty)
3. Fill the sections below. Do not paste credentials or tokens.
4. Put the same digest in `config/tools.json` as `image.image_digest` for that
   tool. The gate needs both. A different digest in the two places refuses
   the run.

The gate refuses a record that has a different digest, a missing
`accepted_by`, a value such as `TODO` or `OWNER_NAME` in `accepted_by`, or any
status other than `accepted`.

## Sections to fill in the copy

### Image

- Upstream repository and tag you inspected:
- Digest (multi-platform index digest, or the platform digest you will pull):
- Date and the person who ran the inspect command:
- Why this image (or why one image per tool, or one Kali-based image):

### What the image holds

- Tools and versions inside the image:
- Licence of each tool:
- Known network behavior at start (update checks, telemetry, callbacks):

### Limits the owner accepts

- Targets and data classes allowed for this image:
- Time, rate and output limits (must not exceed the catalog limits):

### Checks done before acceptance

- Digest recomputed after the pull (command and result):
- Container checks (see `containers/toolbox/README.md`) done on the real
  host (read-only root, no egress outside the target):

### Not approved by this record

This record accepts one image. It does not approve a target, a scan, a
model request or a merge. Each run needs its own approval file.
