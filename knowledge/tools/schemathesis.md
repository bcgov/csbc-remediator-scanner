# Schemathesis (open source, local)

- Checks: property-based API tests from an OpenAPI spec (5xx, schema violations, auth gaps).
- Image: `schemathesis/schemathesis:v4.34.4` digest `sha256:1d25affc81d9ba08d6a6720ec645d6b95722b510d6ca69ff4395ef146d3270fe`.
- Data: none to download; the OpenAPI document comes from the lab/OC target.
- Agent use: modes `schemathesis_anon` and `schemathesis_lab_login` (lab login injected by the runner, never in the catalog), 5 req/s, 10 examples per operation, lab/OC only.
- Limits: parser `parser.schemathesis_junit.v1` and runner wiring (login, mounts) not built yet (`loadable: false`); failures are candidates for Garage verification.
