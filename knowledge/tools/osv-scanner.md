# OSV-Scanner (open source, local)

- Checks: vulnerable dependencies from lockfiles (npm, NuGet, etc.) against the OSV database.
- Image: `ghcr.io/google/osv-scanner:v1.9.2` digest `sha256:239d47ec1a70af430c3cd57524d18e8b2d2dc2f28869384217b64f409ab6650a`.
- Data: `ops/tools-data/osv-db/` offline DB (git-ignored; currently empty until pulled).
- Agent use: catalog mode `osv_example_src` (tool `osv_scanner_src`), source read-only, offline, 300 s max.
- Limits: runner wiring not built yet (`loadable: false`). Needs the offline DB filled first. Package present is not exploitable until verified. Maps to CWE-1104 / ASVS V14.2.
