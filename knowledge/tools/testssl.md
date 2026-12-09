# testssl.sh (open source, local)

- Checks: TLS protocols, ciphers, certificate chain, HSTS, known TLS flaws (Heartbleed, ROBOT, etc.).
- Image: `drwetter/testssl.sh:3.2` digest `sha256:4d416222ad11e88e16c715e99ebb159a8f535e2f052dd722099e0a3955202e82`.
- Data: none; JSON output.
- Agent use: catalog mode `testssl_tls`, 5 req/s, max 200 requests, 600 s, one host:port. Feeds WSTG-CRYP-01, ASVS V9.
- Limits: runner wiring not built yet (`loadable: false`). OC routes terminate TLS at the router, so results describe the platform edge, not the app.
