# Semgrep (open source, local)

- Checks: static analysis (SAST) of source code by rule: injection, unsafe crypto, XSS sinks, hardcoded secrets in C#/JS/React.
- Image: `semgrep/semgrep:1.95.0` digest `sha256:30e6afa99ebd8e7b4115d4904898108eb4bf77025819e9263f09cf14e6f6e549`.
- Data: `ops/tools-data/semgrep-rules/` (csharp.yml, javascript.yml, react.yml), mounted read-only; no registry fetch.
- Agent use: catalog mode `semgrep_example_src` (tool `semgrep_src`), source mounted read-only, no network, 900 s max.
- Limits: runner wiring not built yet (`loadable: false`). Hits are candidates; rules are local and few. Maps to CWE / ASVS V5.
