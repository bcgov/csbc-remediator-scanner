# CSBC Remediator Scanner

[![Lifecycle:Experimental](https://img.shields.io/badge/Lifecycle-Experimental-339999)](https://github.com/bcgov/repomountie/blob/master/doc/lifecycle-badges.md)

CSBC Remediator Scanner is an experimental, single-agent, file-based workflow that
assesses running applications and APIs in approved, non-production environments,
gathers evidence, verifies candidate findings and guides remediation with human
review. It scans first and remediates second: it never remediates a finding it has
not scanned and confirmed.

> **Authorized use only.** Run this tool only against systems you own or have
> explicit, written permission to test, using non-production targets that hold
> synthetic data. Scanning or attacking systems without authorization may be
> illegal. Every verification step needs a named human decision, and agents never
> merge. The software is provided as is, without warranty, and is not certified or
> ready for autonomous production assessment.

## How it works

- A local engine (`runtime/`) runs scan and verification tasks with a Copilot or
  local-model planner, with one human approval per verification, and writes
  reports to `ops/reports/`.
- Verification uses Garage 2.0 (`crates/garage2-rs`), run by `runtime/garage2_run.py`.
- Rust gates (`crates/layer-proxy-rs`, `crates/proxy-rs`, `crates/toolbox-rs`) enforce
  scope and record evidence.
- The workflow is eight stages (`pipeline/00_discover` to `pipeline/07_report`);
  running-application assessment is the default and source-only analysis requires
  explicit selection.
- `agentic.py` only starts a provider (Copilot CLI or a local OpenAI-compatible
  endpoint, which is chat only). It does not own stage order.

## Prerequisites

| Tool | Version | Needed for |
|---|---|---|
| Python | 3.12 or newer | Engine, tools and tests |
| Node.js and npm | 22 | `ui-web` build, evaluation tests, dashboard |
| Rust (cargo) | stable | Building and testing the four Rust crates |
| Docker | recent | Optional: lab targets and scanner images (`containers/`) |
| Copilot CLI | recent | Optional: Copilot planner and `agentic.py` hosted mode |

## Install

```sh
python3 -m pip install -r requirements.txt
# optional: PDF reports (PyMuPDF is AGPL-3.0, see THIRD-PARTY-LICENSES.md)
python3 -m pip install -r requirements-optional.txt
# optional: rebuild the React UI served at /v2
cd apps/ui-web && npm ci && npm run build
```

## Run

```sh
node apps/control-center/generate.mjs > ops/dashboard.html   # home page at / (git-ignored, regenerate any time)
python3 -m runtime serve --dev
```

Without `ops/dashboard.html` the root page falls back to a bare run list. The engine prints a URL such as `http://127.0.0.1:43527/#token=...`. Open it in a
browser; the token is your API key and changes at every restart. Set
`CSBC_GARAGE=2` to use Garage 2.0. See [USER-GUIDE.md](docs/USER-GUIDE.md) for launching
a scan, approving steps and reading reports.

To use the provider launcher instead, run `python3 agentic.py`. Local chat
requires `.agentic.local.json`, based on
[config/agentic.local.example.json](config/agentic.local.example.json). Keep
private configuration and credentials out of Git.

## Test

```sh
python3 -m unittest discover -s test/runtime -p 'test_*.py' -t test/runtime
node --test evaluation/test_control_center.mjs
for c in garage2-rs layer-proxy-rs proxy-rs toolbox-rs; do (cd crates/$c && cargo test --locked); done
python3 tools/check_md_links.py
```

## Repository map

```text
README.md, docs/USER-GUIDE.md Overview and operator guide
AGENTS.md, CONTEXT.md         Agent entry pointer and stage routing
CONTRIBUTING.md, SECURITY.md,
CODE_OF_CONDUCT.md            Project policies
LICENSE, NOTICE,
THIRD-PARTY-LICENSES.md       Licensing (Apache-2.0 and third-party notices)
COMPLIANCE.yaml               bcgov compliance record
requirements.txt              Pinned Python dependencies
requirements-optional.txt     Optional Python extras (PyMuPDF for PDF reports)
agentic.py                    Provider launcher (Copilot CLI or local chat)
identity/                     Agent identity (AGENTS.md) and MANIFESTO.md
pipeline/                     Workflow stages 00_discover .. 07_report
governance/                   Rules, learning policy, preapprovals, prompts
knowledge/                    Decisions, tool notes, apps/ templates
config/                       Portfolio, tools and model configuration
runtime/                      Engine, HTTP API, admin API and web UI
  ui_assets/live/             Live operator UI: plain JS, served at /
  ui_assets/v2/               Built output of ui-web (generated), served at /v2
apps/                         Front ends
  ui-web/                     React/Vite source of the /v2 UI
  admin-web/                  Admin page served at /admin
  control-center/             Static dashboard generator (home page at /)
ui-skin/                      Shared CSS tokens and BC Sans fonts (OFL)
crates/                       Rust crates (each builds on its own with cargo)
  garage2-rs/                 Verifier
  layer-proxy-rs/             Layer door
  proxy-rs/                   Recording proxy
  toolbox-rs/                 Toolbox gate
tools/                        Capabilities and helpers
  toolbox/                    Python toolbox (parsers, runner, evidence)
  verification/               Verification contracts and executor
verification/                 Synthetic verification pilot
containers/                   Dockerfiles and image notes
adapters/                     Assistant-specific instruction adapters
dev_tools/, bin/              Launch shortcuts and helper scripts
docs/brief/                   Archify diagram sources and presentations
ops/                          Generated architecture views and operations notes
evaluation/                   Tests and measurements of the agent
test/                         Runtime unit tests and lab fixtures
.github/                      CI, security workflows and Dependabot
```

`runtime/ui_assets/live/` is the live UI and is edited by hand; a browser refresh
picks up changes. `runtime/ui_assets/v2/` is generated by `npm run build` in
`apps/ui-web/` (do not edit it by hand).

## Documentation

- [User guide](docs/USER-GUIDE.md)
- [Architecture manifesto](identity/MANIFESTO.md) and [agent identity](identity/AGENTS.md)
- [Stage contracts](pipeline/README.md) and [routing](CONTEXT.md)
- [Governance rules](governance/rules.md) and [knowledge index](knowledge/index.md)
- [Capabilities](tools/README.md), [runtime](runtime/README.md) and [operations](ops/README.md)
- [Evaluation](evaluation/README.md) and [lab reports](test/README.md)
- [Garage verification pilot](verification/README.md)

## Contributing, security and license

See [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md) and
[CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md). Licensed under the Apache License 2.0
([LICENSE](LICENSE)); third-party components are listed in
[THIRD-PARTY-LICENSES.md](THIRD-PARTY-LICENSES.md). BC Sans is distributed under
the SIL Open Font License; the Government of British Columbia logo and Province
wordmark are not included and are not licensed for use with this project.
