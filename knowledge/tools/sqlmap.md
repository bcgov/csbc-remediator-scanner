# sqlmap (open source, local)

- Checks: SQL injection in a given URL/parameter (WSTG-INPV-05).
- Image: `parrotsec/sqlmap:latest` digest `sha256:87c628df108ea6d3d4eaad4ec7795e97d3cda42cc0db6da22dea49f18dc46c9d` (floating tag; digest pins it).
- Data: none; output stays in a tmpfs session dir.
- Agent use: catalog mode `sqlmap_low`, DETECTION ONLY: `--level 1 --risk 1`, 1 req/s, max 300 requests, 900 s, lab only. Never `--dump`, `--os-shell` or data extraction.
- Limits: runner wiring not built yet (`loadable: false`). Needs explicit approval and a known parameter; never against OC/production.
