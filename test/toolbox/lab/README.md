# Synthetic lab run (internal_lab mode)

This folder runs nmap and ZAP baseline against the repository synthetic lab
(`test/verification-pilot`). The target is a disposable container. Nothing here
is a real service. A placeholder approval is not an attestation and not real
authorization.

`internal_lab` mode proves that the run network has no route out and that only
the tool container and the one labelled lab container are on it. It does not
prove what the tool sends to the lab. A real target still needs the iptables
rule (see `containers/toolbox/README.md`).

## Before the first run (owner)

1. Accept both images and put each digest in `config/tools.json` and in its
   decision record `knowledge/decisions/toolbox-image-<tool>.md`. See the
   owner steps in `containers/toolbox/README.md`. Pull each image by digest
   (`--pull never` is used at run time).
2. The catalog sets `parser_status` to `fixture_validated`. That is enough for
   a lab run. Change it to `live_validated` only after you compare the parser
   with a real result.

## Commands, in order

Run them from the repository root.

1. Start the lab. The script prints the container name.

   ```
   bash test/toolbox/lab/run_lab.sh
   ```

2. Make an approval from the template. Use a new `run_id` for each run. Set
   `issued_at` to now and `expires_at` to at most 24 hours later (UTC). The
   times in the template are old placeholders, so a copy fails until you set
   them. `lab_container` must equal the name that step 1 printed. The file
   must be owned by you with mode 0600.

   ```
   cp test/toolbox/lab/approval.nmap.example.json /tmp/approval.nmap.json
   chmod 600 /tmp/approval.nmap.json
   ```

   Edit `run_id`, `issued_at`, `expires_at` and, if needed, `lab_container`.
   Do the same for `approval.zap.example.json`.

3. Check the run without running it:

   ```
   python3 -m tools.toolbox run nmap_connect_scan --approval /tmp/approval.nmap.json \
     --out /tmp/nmap-bundle --lab-container csbc-lab-synthetic --dry-run
   ```

4. Run nmap, then ZAP. `--out` must not exist or must be empty.

   ```
   python3 -m tools.toolbox run nmap_connect_scan --approval /tmp/approval.nmap.json \
     --out /tmp/nmap-bundle --lab-container csbc-lab-synthetic
   python3 -m tools.toolbox run zap_baseline --approval /tmp/approval.zap.json \
     --out /tmp/zap-bundle --lab-container csbc-lab-synthetic --set spider_minutes=1
   ```

5. Render each report:

   ```
   python3 tools/run_report.py --run-dir /tmp/nmap-bundle --out /tmp/nmap-report
   python3 tools/run_report.py --run-dir /tmp/zap-bundle --out /tmp/zap-report
   ```

6. Remove the lab:

   ```
   bash test/toolbox/lab/stop_lab.sh
   ```

## What the parent does

- It creates the run network with `--internal`, attaches the lab container with
  `docker network connect --alias lab.test`, and checks (read-only) that the
  network is internal, that only the lab container is on it, and that the lab
  container has the label `csbc.lab=synthetic`.
- After the run it removes the tool container, runs `docker network
  disconnect`, then `docker network rm`, also after a timeout or an error.
- Any other container on the network, a missing label, or a network that is
  not internal stops the run.
