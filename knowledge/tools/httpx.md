# httpx (open source, local)

- Checks: fingerprint of a host: status, title, server, tech stack, TLS info, redirects.
- Image: `projectdiscovery/httpx:v1.12.0` digest `sha256:f8275a7c6aaec187249df9eaf4ad9196f4677adfc6a51a47b4aaa1d4db4f8ffc`.
- Data: none; output JSONL.
- Agent use: catalog mode `httpx_fingerprint`, 5 req/s, max 200 requests, 300 s, one in-scope host (lab/OC only). Feeds recon (WSTG-INFO-02/08).
- Limits: runner wiring not built yet (`loadable: false`). Fingerprints are informational, not findings.
