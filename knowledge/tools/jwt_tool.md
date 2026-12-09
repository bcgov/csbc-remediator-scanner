# jwt_tool (open source, local)

- Checks: JWT weaknesses: alg=none, weak HS secret, unsigned/tampered claims, missing exp (WSTG-SESS-10, ASVS V3).
- Image: `ticarpi/jwt_tool:v2.3.0` digest `sha256:1828f4e611b29e78f6823275b4a715a02427897aa7cb7def3ed1a6e126ec4cbd`.
- Data: none; the token is passed by file/env, never printed or logged.
- Agent use: catalog mode `jwt_tool_checks`, 1 req/s, max 50 requests, 300 s, lab only. Token comes from `tools/get-token.sh`.
- Limits: runner wiring not built yet (`loadable: false`). Secret brute force uses a tiny local list only. Report redacts the token. Fix cites OWASP JWT Cheat Sheet.
