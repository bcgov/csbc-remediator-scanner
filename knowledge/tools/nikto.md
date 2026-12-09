# Nikto (open source, local)

- Checks: web server misconfigurations, default files, outdated server banners, risky HTTP methods.
- Image: `secfigo/nikto:latest` digest `sha256:fdb9c08ee732d6ef85c4321c276af0acacc6bcf478980540387ef80ba1818799` (floating tag; digest pins it).
- Data: bundled plugin DB inside the image; no updates online.
- Agent use: catalog mode `nikto_misconfig`, 5 req/s, max 500 requests, 900 s, one host, lab/OC only. Feeds WSTG-CONF.
- Limits: runner wiring not built yet (`loadable: false`). Noisy, many false positives; overlaps ZAP and nuclei, so dedupe before reporting.
