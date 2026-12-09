---
type: decision
tags: [tools, toolbox, containers, image, acceptance]
updated: 2026-11-18
status: accepted
tool: nmap_connect_scan
image_digest: sha256:96f6ed194519b62421a1a1c57809e65a7f94d2aa1c8c25676f247e5e148c0827
accepted_by: repository maintainer
source: explicit owner statement in the current development conversation, "si acepto esas dos"
---
# Accept the nmap image for nmap_connect_scan

The owner accepts this image for the tool `nmap_connect_scan`.

### Image

- Upstream repository and tag inspected: `instrumentisto/nmap:7.98` on Docker Hub.
  It is a community image. nmap does not publish its own image.
- Digest (multi-platform index): `sha256:96f6ed194519b62421a1a1c57809e65a7f94d2aa1c8c25676f247e5e148c0827`
- Date and person: 2026-11-18. The digest came from
  `docker buildx imagetools inspect instrumentisto/nmap:7.98`, run by the
  assistant at the owner's request. The owner accepted it in the conversation.
- Why this image: nmap has no official image. This one is small (about 59 MB)
  and pinned by digest, so the tag cannot move.

### What the image holds

- Tool: nmap 7.98.
- Licence: Nmap Public Source License. Free for internal use.
- Known network behavior at start: none known. The run network is `--internal`
  anyway, so the container has no route out.

### Limits the owner accepts

- Targets and data classes allowed for this image: the synthetic lab only
  (placeholder approval, data class synthetic). A real target needs a new
  decision.
- Time, rate and output limits: the catalog limits in `config/tools.json`.

### Checks done before acceptance

- Digest recomputed after the pull: `docker pull instrumentisto/nmap@sha256:96f6ed19...c0827`
  printed the same digest, and `docker images --digests` shows it.
- Container checks on the real host (read-only root, no egress): done by the
  first lab run. See the run bundle.

### Not approved by this record

This record accepts one image. It does not approve a target, a scan, a
model request or a merge. Each run needs its own approval file.
