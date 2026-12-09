# Dalfox (open source, local)

- Checks: reflected/DOM XSS in given URL parameters (WSTG-INPV-01).
- Image: `hahwul/dalfox:v3.3.0` digest `sha256:1712f87d38821f2c3ef807d1a8c8e18ac3e5e30acd44d781d48299c9a8c5c8fe`.
- Data: none; JSON output. No blind-XSS callback (no outbound hosts).
- Agent use: catalog mode `dalfox_xss`, 5 req/s, max 300 requests, 900 s, one host, lab only.
- Limits: runner wiring not built yet (`loadable: false`). Needs parameter URLs (from katana/ZAP). Hits are candidates until verified; stored XSS not covered. Fix cites OWASP XSS Prevention Cheat Sheet.
