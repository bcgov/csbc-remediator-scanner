# Gitleaks (open source, local)

- Checks: secrets (keys, tokens, passwords) in a source tree and git history.
- Image: `zricethezav/gitleaks:v8.21.2` digest `sha256:0e99e8821643ea5b235718642b93bb32486af9c8162c8b8731f7cbdc951a7f46`.
- Data: none (built-in rules); source mounted read-only.
- Agent use: catalog mode `gitleaks_example_src` (tool `gitleaks_src`), no network, 300 s max. Run with `--redact` so secret values never reach reports.
- Limits: runner wiring not built yet (`loadable: false`). Entropy rules give false positives; a hit is rotated, never printed. Maps to CWE-798.
