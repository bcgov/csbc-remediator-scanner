# Nuclei (open source, local)

- Checks: HTTP exposures, misconfigurations and known CVEs by template (finds /hangfire, /debug-ui style panels that ZAP skips).
- Image: `projectdiscovery/nuclei:v3.11.1` digest `sha256:582d5546902e67052097cb2d07296c642d50a1afc5e44623cb038845df9a32eb`.
- Data: `ops/tools-data/nuclei-templates/` = nuclei-templates v10.5.3 (pulled 2026-12-03, git-ignored). Run with `-duc` so nothing updates online.
- Agent use: catalog mode `nuclei_exposures` (tool `nuclei_templates`), rate 5 req/s, one host, lab/OC only. Findings go through Garage verification like ZAP.
- Limits: parser `parser.nuclei_jsonl.v1` and runner wiring not built yet (`loadable: false`); template hits are candidates, not confirmed.
