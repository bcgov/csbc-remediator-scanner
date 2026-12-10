---
type: decision
tags: [tools, toolbox, containers, image, acceptance]
updated: 2026-11-25
status: accepted
tool: zap_full_active
image_digest: sha256:9624669db72f54d86c4b46a7064518bd9bf79d8c61a4c31befa9923489f328af
accepted_by: repository maintainer
source: explicit owner statement in the development conversation 2026-11-25, "perfect, thanks, for this, open a ticket, record it, and we will check that everything is fine and close the ticket if everything is fine" (translated from Spanish)
---
# Accept the ZAP image for zap_full_active

The owner accepts this image for the tool `zap_full_active`. The owner was
asked "Do you also accept the ZAP image for zap_full_active?" (translated from Spanish) and answered with
the words in `source`.

### Image

- Upstream repository and tag: `ghcr.io/zaproxy/zaproxy:stable`, the same image
  and digest as `zap_baseline`. See `toolbox-image-zap_baseline.md`.
- Digest (multi-platform index): `sha256:9624669db72f54d86c4b46a7064518bd9bf79d8c61a4c31befa9923489f328af`
- Why this image: it is the official ZAP image and it holds `zap-full-scan.py`.
  The digest pins it, so the `stable` tag can move without changing this run.

### Limits the owner accepts

- Targets and data classes allowed for this image: the synthetic lab only
  (data class synthetic). A real target needs a new decision.
- Time, rate and output limits: the catalog limits in `config/tools.json`.
- Runtime user and mounts: as in the `zap_baseline` record.

### Not approved by this record

This record accepts one image for one tool. It does not approve a target, a
scan, a model request or a merge. Each run needs its own approval file.
