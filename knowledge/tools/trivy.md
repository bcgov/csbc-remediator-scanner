# Trivy (open source, local)

- Checks: known CVEs in OS and language packages (image or source tree), plus secrets and misconfig.
- Image: `aquasec/trivy:0.77.0` digest `sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36`.
- Data: `ops/tools-data/trivy-cache/` holds the vulnerability DB (v2, UpdatedAt 2026-12-04, 1.8 GB, git-ignored). Run with `--skip-db-update --offline-scan`.
- Agent use: modes `trivy_image_example` (image `registry.example.com/example-service/api:dev`) and `trivy_fs_example` (`~/projects/example-service-src` mounted as `/src`). Offline, no network target.
- Limits: DB ages (NextUpdate 2026-12-05); refresh by hand with a pinned `--download-db-only`. Parser `parser.trivy_json.v1` and runner wiring not built yet (`loadable: false`). CVE present is not exploitable until verified.
