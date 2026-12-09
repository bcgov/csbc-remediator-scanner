---
type: decision
tags: [tools, toolbox, containers, image, acceptance]
updated: 2026-11-18
status: accepted
tool: zap_baseline
image_digest: sha256:9624669db72f54d86c4b46a7064518bd9bf79d8c61a4c31befa9923489f328af
accepted_by: repository maintainer
source: explicit owner statement in the current development conversation, "si acepto esas dos"
---
# Accept the ZAP image for zap_baseline

The owner accepts this image for the tool `zap_baseline`.

### Image

- Upstream repository and tag inspected: `ghcr.io/zaproxy/zaproxy:stable`.
  It is the official image of the ZAP project.
- Digest (multi-platform index): `sha256:9624669db72f54d86c4b46a7064518bd9bf79d8c61a4c31befa9923489f328af`
- Date and person: 2026-11-18. The digest came from
  `docker buildx imagetools inspect ghcr.io/zaproxy/zaproxy:stable`, run by the
  assistant at the owner's request. The owner accepted it in the conversation.
- Why this image: it is the official ZAP image and it holds the baseline script.
  The digest pins it, so the `stable` tag can move without changing this run.

### What the image holds

- Tool: OWASP ZAP with `zap-baseline.py`. The ZAP version is printed by the
  first run and is not recorded here yet.
- Licence: Apache 2.0.
- Known network behavior at start: ZAP can check for add-on updates when it
  starts. The run network is `--internal`, so the check cannot leave the
  machine and may print warnings.

### Limits the owner accepts

- Targets and data classes allowed for this image: the synthetic lab only
  (placeholder approval, data class synthetic). A real target needs a new
  decision.
- Time, rate and output limits: the catalog limits in `config/tools.json`.
  The baseline spiders links on the whole host from the start URL; the limits
  are the minutes and the request budget, not the route.

- Runtime user and mounts (found by the first real run): the image runs as its
  own non-root user `zap` (uid 1000, home `/home/zap`), not uid 10001. The
  output directory is mounted at `/zap/wrk` and the report name is relative
  (`-J zap.json`). The scratch tmpfs mounts `/tmp` and `/home/zap` use
  `mode=1777`. nmap keeps uid 10001.

### Checks done before acceptance

- Digest recomputed after the pull: `docker pull ghcr.io/zaproxy/zaproxy@sha256:9624669d...328af`
  printed the same digest, and `docker images --digests` shows it (3.75 GB).
- Container checks on the real host (read-only root, no egress): done by the
  first lab run. See the run bundle.

### Not approved by this record

This record accepts one image. It does not approve a target, a scan, a
model request or a merge. Each run needs its own approval file.
