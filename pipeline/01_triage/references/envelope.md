# Reference assessment envelope v2
Each `data/<domain>.json` has:
- `targetRepo`, `appMetadata` (languages, frameworks)
- `data.summary` (counts, components analysed)
- `data.findings[]` with `id` (e.g. VULN-001), `domain`, `component`, `title`, `severity`, `confidence`, `location.file/startLine/endLine`, `description`, `evidence`, `mitigatingControls`, `relatedFindings`

Domain files vary by app. Read the folder listing, not a fixed list.
Known traps:
- Per-app risk score saturates at 100. Do not use it to rank.
- `github-*.json` may report zero because the API was unavailable. Zero is not "no alerts".
- Dashboard finding counts and report counts can differ. Count from the JSON.
