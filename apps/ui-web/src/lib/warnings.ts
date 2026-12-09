// Snapshot values from the dashboard generator (apps/control-center); no API serves them.
export const APPS_TRACKED = 10
export const WARNINGS = ["example-service", "oc-example-service", "oc-example-api", "synthetic-lab"].flatMap((a) => [
  `Missing input: knowledge/apps/${a}/index.md`,
  `Missing section: knowledge/apps/${a}/index.md — Finding status`,
])
