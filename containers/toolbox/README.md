# CSBC Remediator Scanner toolbox containers

Status: code only. No Dockerfile exists. No image is built, pinned or
accepted. The parent code is in `tools/toolbox/`. The catalog is
`config/tools.json`. The decision record is
`knowledge/decisions/2026-11-19-security-toolbox.md`.

## The two tools

Both are tier 1 (reconnaissance). Both run against the synthetic lab only.

| Tool ID | What it does |
|---|---|
| `nmap_connect_scan` | nmap TCP connect scan (`-sT`) of the approved ports of one host. No raw sockets, no capabilities. |
| `zap_baseline` | OWASP ZAP baseline: a limited spider plus passive rules, one approved URL. Sends GET and HEAD only. |

A tier 2 or tier 3 catalog entry is refused: "tier 2 and tier 3 tools are not
supported in this version".

## Run steps

The parent process (not the model) does these steps for each run:

1. Check the catalog entry, the approval and the typed values. Build the argv
   from the catalog template. No shell, no free-form argument.
2. Check that the image digest is set and that an accepted decision record has
   the same digest (the image gate).
3. Check the egress gate (real target) or the lab checks (lab mode).
4. Check the approval ledger: a run id or an approval file can be used once.
5. Create a Docker network for the run (`--internal` in lab mode only; a real
   run keeps normal NAT egress, restricted by the owner's firewall rule).
6. Start the container: non-root user, read-only root, all capabilities
   dropped, `no-new-privileges`, CPU, memory and pid limits, no host network,
   no Docker socket, one output directory only, no secrets in argv or
   environment.
7. Enforce the time limit. Bound stdout, stderr and the output file.
8. Treat all output as untrusted data. Parse it, write the bundle
   (`tools/toolbox/evidence.py`) and record the approval in the ledger.
9. Remove the container, the network and the temporary files.

Check a run without running it:

```
python3 -m tools.toolbox run <tool> --approval FILE --out DIR --dry-run
```

Make a report from a bundle: `python3 tools/run_report.py --run-dir DIR --out DIR`.

## Gates

- Egress gate (real target): the owner adds a host firewall rule in the
  `DOCKER-USER` chain with the comment `csbc-toolbox-egress:<rule id>` that
  DROPs or REJECTs the bridge of the run network. The same `<rule id>` must be
  in the catalog (`network_policy.egress_rule_id`) and in the approval
  (`egress_rule_id`). The code only checks, read-only, that such a rule exists.
  It does not prove that the rule set blocks every other destination. The
  shipped catalog has `egress_rule_id` null, so every real run is refused. The
  owner must verify the rules on the real host.
- Parser level: each catalog entry has `parser_status`. A lab (placeholder)
  approval needs `fixture_validated`. Any other approval needs
  `live_validated`. Both shipped parsers are `fixture_validated`.
- Approval file: a regular file owned by the current user, mode 0600 or
  narrower, valid for at most 24 hours. It is recorded in the local ledger
  (`ops/workspace/toolbox-approval-ledger.jsonl`) after the bundle is written.
  This does not prove who wrote the file.
- Plan check: `check_plan_is_safe` trusts no plan field. It rebuilds the docker
  argv and the tool arguments from the run id, the catalog and the approval.
- Output directory: made by the parent in a private parent (mode 0700), child
  mode 1733, so the container user can create files but cannot list or read
  them.
- Temporary files: each catalog entry lists its `tmpfs` mounts
  (`rw,noexec,nosuid,size=<n>m,mode=1777`, at most 512 MB each), so the non-root
  container user can write them. `zap_baseline` uses `/tmp` and `/home/zap`.
- Container user and output: each catalog entry may set `container_user`
  (numeric `uid:gid`, never root; default `10001:10001`) and `output`
  (`mount` and `file`). `nmap_connect_scan` keeps uid 10001. `zap_baseline` runs
  as the image own non-root user (`1000:1000`, home `/home/zap`), mounts the
  output directory at `/zap/wrk` and writes `zap.json` there; the argv holds the
  relative name `-J zap.json`, because the ZAP script joins it with `/zap/wrk`.

## Lab mode (`internal_lab`)

For the synthetic lab only:

```
python3 -m tools.toolbox run <tool> --approval FILE --out DIR --lab-container NAME
```

It replaces the iptables rule for a lab run. It is accepted only when all of
these hold: the approval is a placeholder approval with data class
`synthetic`; the approved host ends in `.test`, `.invalid` or `.localhost`; the
approval field `lab_container` equals `--lab-container`; and the catalog egress
mode is `internal` or `internal_lab`.

The parent attaches the lab container to the run network with an alias. Before
the tool starts and after it ends, read-only `docker network inspect` and
`docker inspect` must show: the network is internal, the lab container is the
only one on it, and it has the label `csbc.lab=synthetic`. After the run the
parent removes the tool container and the network, also after a timeout or an
error. This proves that the network has no route out. It does not prove what
the tool sends to the lab. Helper scripts and exact commands:
`test/toolbox/lab/README.md`.

## Owner steps to accept an image

The owner does these steps. Code and agents must not run them. Replace
`<tool>`, `<repo>` and `<tag>` with the values from `config/tools.json`
(`image.upstream`). Run them only after you approve the pull.

1. Read the upstream repository, its licence and its release notes. Choose a
   tag. Do not use `latest`.
2. Get the digest without pulling the image layers:

   ```
   docker buildx imagetools inspect <repo>:<tag> | sed -n 's/^Digest: *//p'
   ```

   The value looks like `sha256:` followed by 64 lower-case hex characters.
3. Copy the template and fill it:

   ```
   cp knowledge/decisions/2026-11-19-toolbox-image-acceptance-template.md \
      knowledge/decisions/toolbox-image-<tool>.md
   ```

   In the copy set `type: decision`, `status: accepted`, `tool: <tool>`,
   `image_digest: <digest>` and `accepted_by: <your name or label>`. Fill the
   sections. Never paste a credential.
4. Put the same digest in `config/tools.json` at `image.image_digest` for that
   tool. The gate trusts the digest and the decision record together.
5. Pull by digest. This is the first time the image layers are downloaded:

   ```
   docker pull <repo>@<digest>
   ```

6. Check that the local image matches the digest:

   ```
   docker image inspect --format '{{index .RepoDigests 0}}' <repo>@<digest>
   ```

   The output must end with the same digest. If it does not, delete the image
   (`docker image rm <repo>@<digest>`) and stop.
7. Run the tests and a dry run. The image gate now shows `"passes": true`:

   ```
   PYTHONPATH=.:tools:evaluation python3 -m unittest discover -s evaluation -p "test_toolbox*.py"
   python3 -m tools.toolbox run <tool> --approval <approval.json> --out <dir> --dry-run
   ```

8. Check the container settings and the network isolation on the real host
   before the first lab run. Each run still needs its own approval file.

To withdraw an acceptance: set `image_digest` back to `null` in the catalog or
change the record `status` to anything other than `accepted`. The gate refuses
the tool at the next run.

## Limits

- Pull by digest, never by tag. Pull only after the owner accepts the image.
- No update of tools or templates at run time.
- No Docker socket. No mount of the repository, the home directory or a
  credential file.
- No tool that needs raw sockets or extra capabilities. A new tool, or a new
  tier, needs a new owner decision.
- Docker network rules depend on the host. The code was tested with fakes. No
  Docker or `iptables` call was made.
