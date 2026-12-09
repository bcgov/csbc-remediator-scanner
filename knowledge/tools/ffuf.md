# ffuf (open source, local)

- Checks: content/path discovery by wordlist (hidden paths, backup files, admin panels).
- Image: `secsi/ffuf:latest` digest `sha256:ee0390afbb0471c18cb6c0407191b424d86dc4ab30c04fb93b3908751a33bc5e` (tag is floating; the digest pins it).
- Data: small wordlist shipped with the pack; no downloads.
- Agent use: catalog mode `ffuf_discovery`, 5 req/s, max 500 requests, 900 s, one host, lab/OC only. Feeds WSTG-CONF-04/05.
- Limits: runner wiring not built yet (`loadable: false`). 500-request cap means a short list only; 200 responses on SPAs are false positives.
