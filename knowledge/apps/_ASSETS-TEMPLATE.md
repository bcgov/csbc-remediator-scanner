---
type: app-asset-index
schema_version: 1
app_id: "<app-id>"
---
# Asset observations

Copy to `knowledge/apps/<app-id>/assets.md` and replace `<app-id>` in the header. Add one row per
observed asset. Kind is one of application, service, endpoint, container, host, domain. Status is
observed, historical or unconfirmed. Evidence is a repository path under `pipeline/` or `knowledge/`.
A missing entry does not mean the asset does not exist. Keep secrets and personal data out.

## Assets

| Asset ID | Kind | Component | Technology / version | Observed at | Status | Evidence | SHA-256 | Limits |
|---|---|---|---|---|---|---|---|---|
