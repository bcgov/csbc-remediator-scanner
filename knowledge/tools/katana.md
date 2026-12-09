# Katana (open source, local)

- Checks: crawls a site to list URLs, forms, JS endpoints (attack-surface map).
- Image: `projectdiscovery/katana:v1.9.0` digest `sha256:5ef26e3fe506130acd818f098e63c4b295b399af501df29a9509d5c872b5e456`.
- Data: none; output JSONL.
- Agent use: catalog mode `katana_crawl`, 5 req/s, max 500 requests, 600 s, scope-limited to the target host. Feeds WSTG-INFO-06/07.
- Limits: runner wiring not built yet (`loadable: false`). No JS-heavy auth flows without headless mode; discovery only, no findings.
