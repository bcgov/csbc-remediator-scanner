---
type: decision
tags: [tools, toolbox, security-tools, zap, nmap, authorization, containers]
updated: 2026-11-19
source: explicit owner request in the current conversation
---
# Security toolbox: two bounded tools

Status: code under `tools/toolbox/` (library and CLI, tested with an injected
runner). This record does not approve a target, a scan, a model request, a
tool image, a dependency, or a merge. No tool image is pinned or accepted. No
tool has run. The catalog is `config/tools.json`. The container notes are
`containers/toolbox/README.md`.

## Decision

The agent uses real security tools as bounded capabilities. This version has
two tools, both tier 1, both for the synthetic lab only (`example-api-os`, no longer in this repository,
`test/verification-pilot`, `containers/verification/`):

| Tool ID | Why it is tier 1 |
|---|---|
| nmap_connect_scan | TCP connect only. No raw sockets. Bounded ports and rate. |
| zap_baseline | Spider limited by time, plus passive rules. A request budget applies. |

The catalog holds no other tool. A tier 2 or tier 3 entry makes the loader
refuse the whole catalog, and the run path refuses any tool whose tier is not 1
("tier 2 and tier 3 tools are not supported in this version"). A new tool, or
active testing, needs a new owner decision and new code.

## Safety model

These rules come from AGENTS.md and governance/rules.md. They do not change.

1. The model never gets a shell, a browser or a free-form command. A tool is a
   catalog entry. The model may only propose a tool ID and typed values.
2. Code fills an exact argv template. It validates each value by type. It
   rejects any deny-list flag. It never uses a shell.
3. Permission covers only bounded connectivity and non-invasive reconnaissance
   for one named run. An approval names the exact target, route, method, data
   class, identity reference and limits, and is valid for at most 24 hours.
4. Everything fails closed. A missing approval, digest, parser or scope value
   is a refusal.
5. Evidence is measured and hashed (SHA-256). Missing measurements stay
   unavailable. They are never estimated.
6. Model output is never a verdict. Tool output is untrusted data. A tool
   signal is a candidate, never a finding.
7. The tool wrapper is a capability worker (code). It does not choose a stage,
   widen scope or select a target. `pipeline/` stays the workflow authority.
8. Run `tools/recon.sh` before any scan step, as the host rules require.

## Controls in code

- Image gate: a tool runs only with a catalog digest and an accepted record
  `toolbox-image-<tool>.md` with the same digest. The template is
  `knowledge/decisions/2026-11-19-toolbox-image-acceptance-template.md`.
- Egress gate: a real target needs an owner firewall rule (iptables mode).
  The synthetic lab uses `internal_lab` mode with read-only inspect checks.
  The run network is always `--internal`.
- Plan check: `check_plan_is_safe` trusts no plan field. It allowlists the
  docker flags and rebuilds the tool arguments from the catalog.
- Container user, output and scratch: `nmap_connect_scan` runs as uid 10001.
  `zap_baseline` runs as the image own non-root user (uid 1000), mounts its
  output at `/zap/wrk` (argv `-J zap.json`, a relative name) and uses
  `mode=1777` scratch tmpfs. The catalog sets these per tool; root is refused.
- Approval file: regular file, owned by the current user, mode 0600 or
  narrower. A local ledger makes each approval single use. A signature, or a
  file owned by a separate owner account, is open for later.
- Target classification refuses metadata addresses and IPv6 forms that embed an
  IPv4 address. Placeholder approvals allow only loopback, `localhost` and
  `.test`, `.invalid` or `.localhost` names.
- Parser gate: a lab approval needs a parser that is `fixture_validated`. Any
  other approval needs `live_validated`.
- The evidence writer replaces every address, host name and URI host with a
  `target-<hash>` token. Reports show catalog template placeholders, not
  target addresses.
- `tools/run_report.py` makes the report from the bundle (see
  `tools/run-report.md`).

## Results

A parser reads the bounded output as untrusted data. A parser that is missing
or fails makes the result `unavailable`. An alert or an open port is a
candidate signal. A finding needs a deterministic rule plus owner review. A
signal that no second source confirms stays a candidate. Tool severity labels
are stored as data. They are not the verdict.

## Out of scope

- Tier 2 active detection and tier 3 exploitation.
- Brute force, password guessing, denial of service and load tests.
- Any shell, browser or free-form argument for the model.
- Production targets and production credentials.
- Deploying, tunnels, credential minting, seeding data, state changes.
- Tool or template auto-update at run time.
- Scanning anything that is not the approved target.

## Status

Code and tests with fakes only. No Docker call was made. The image digests are
null, so a real run is refused by the image gate. Open before a lab run: the
owner accepts each image, and checks the container settings and the network
isolation on the real host.
