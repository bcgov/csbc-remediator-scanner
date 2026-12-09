# Memory index
Owner for all apps: the repository owner. Work only in personal forks; never touch the upstream organisation repositories.

## Source of truth
Knowledge owns durable application facts: owners, findings, residuals, and accepted decisions.
Stage output owns the evidence and conclusions for that stage. `ops/run-log.md` owns run and
stage timestamps, status, and measured operational metrics; it is not a second findings store.
The control-center dashboard is a read-only view derived from these sources.

## Application records

Application records live in `apps/<app>/index.md`, created from `apps/_TEMPLATE.md` when an application
is started. Example: `apps/example-api/index.md`, a synthetic target running in local Docker. Each record
names its owner.

- Open tools (local images + data): [nuclei](tools/nuclei.md), [trivy](tools/trivy.md),
  [schemathesis](tools/schemathesis.md), [semgrep](tools/semgrep.md),
  [gitleaks](tools/gitleaks.md), [osv-scanner](tools/osv-scanner.md),
  [httpx](tools/httpx.md), [katana](tools/katana.md), [ffuf](tools/ffuf.md),
  [nikto](tools/nikto.md), [testssl](tools/testssl.md), [sqlmap](tools/sqlmap.md),
  [dalfox](tools/dalfox.md), [jwt_tool](tools/jwt_tool.md), [newman](tools/newman.md),
  [bruno](tools/bruno.md), [burp](tools/burp.md) (manual, director only).

The individual records state technical evidence and owner acceptance separately.
Normalization on 2026-11-03 did not run new scans or accept stage outputs.

## External CVE sources

- [OpenCVE](https://app.opencve.io/cve/): public page, no token. For each CVE in a
  finding the report links `https://app.opencve.io/cve/<CVE-ID>` (`tools/risk_priority.py`).
  KEV/EPSS stay offline via `bin/projects/csbc_fetch_kev_epss.sh`.

## Reviewed recipes

Store app-specific verification recipes in `apps/<app>/recipes/`. Each app's
`recipes/index.md` lists recipe IDs, paths, and review status; each recipe file
records applicability, prerequisites, bounded method, expected evidence,
limitations, and required authorization. Mark agent-generated submissions as
`candidate`. Select only entries explicitly marked `reviewed` and applicable to
the current app and verified technology/version. A reviewed recipe does not
grant target permission; use the current run's scope and approval gates.
Create the registry from [the app recipe index template](apps/_RECIPES-INDEX-TEMPLATE.md)
and each recipe from [the recipe template](apps/_RECIPE-TEMPLATE.md).

An agent may propose a candidate only in a knowledge-only PR from a new branch
based on `dev` to `dev`, after the session opt-in. The PR may add a recipe and
update the app recipe index, with the status `candidate`. Only a human reviewer
may change its status to `reviewed`; a human must review and merge it before
future runs can select it. Do not edit active Knowledge directly, mark a
candidate reviewed, or merge a proposal as the agent.

## App-scoped knowledge subdivisions

The existing app index, findings and recipes keep their paths. Two optional
record types extend the same Knowledge layer; they are not new layers:

| Record | Location | Source template |
|---|---|---|
| Application facts and owner | `apps/<app>/index.md` | [App template](apps/_TEMPLATE.md) |
| Asset observations | `apps/<app>/assets.md` | [Asset inventory](apps/_ASSETS-TEMPLATE.md) |
| Findings | `apps/<app>/discovered/` | Existing finding format |
| Verification procedures | `apps/<app>/recipes/` | Existing recipe templates |
| Lesson records and review claims | `apps/<app>/lessons/` | [Lesson](apps/_LESSON-TEMPLATE.md) and [registry](apps/_LESSONS-INDEX-TEMPLATE.md) |

Use stable app/record IDs, applicability, exact evidence references, measured
digests, observation dates and explicit limits. Original evidence remains in
stage outputs. Execution metadata remains in Operations. Tools and executable
adapters remain in Capabilities. Do not duplicate those stores here.

Create an optional inventory or lesson registry only when there are records
to admit through the existing review process. Missing files mean no records
are registered, not that no assets or useful lessons exist. No migration,
automatic import or new active fact is implied by these templates.

Candidate lessons are proposals, not active Knowledge. Adding a template
does not authorize publication, a lesson PR, agent self-review or instruction
changes. The existing session opt-in permits recipe-only proposals. No lesson
selection or execution behavior is added by this structure.

The Control Center can display these optional index tables. It does not read
asset evidence or lesson bodies, authenticate review claims, verify digests,
or activate a lesson. The original source records remain authoritative.

## Reference inventory
A local benchmark of reference findings may exist at `benchmark/<app>/data/*.json`; it is kept out of the
repository. Do not load benchmark answers during scanner discovery.

Copy `apps/_TEMPLATE.md` to `apps/<app>/index.md` when you start an app.

## Other
| File | Type | Summary |
|---|---|---|
| decisions/example-decision.md | decision | Example format |
| decisions/2026-11-13-premerge-evidence-handoff.md | decision | Owner-side recipe templates, machine-readable pair evidence, and post-merge Stage 06 boundary |
| decisions/2026-11-13-session-autonomy-and-recipe-proposals.md | decision | Welcome opt-in, reviewed recipe selection, and human-reviewed knowledge PR boundary |
| decisions/2026-11-03-no-rag.md | decision | Memory is file-based; no RAG, and when to revisit |
| decisions/2026-11-04-assessment-modes.md | decision | Running assessment is default; source-only is explicit and permissions are scoped |
| decisions/2026-11-05-development-handoffs.md | decision | Verified development handoffs advance with human acceptance pending; sensitive-action gates stay separate |
| decisions/2026-11-05-development-observability.md | decision | Dev-only local run records with bounded metadata, separate approval references and explicit coverage limits |
| decisions/2026-11-12-stage-lifecycle-hooks.md | decision | Explicit dev-only stage entry/exit records; no orchestration, gate checks, or inferred acceptance |
| decisions/2026-11-12-architecture-presentation-reference.md | decision | User-confirmed PowerPoint reference: five architectural layers plus Operations; presentation vision is not implementation or permission |
| corpus/sources.json | data | Pinned OWASP (WSTG, ASVS, Top10, API Top10, Cheat Sheets) + MITRE CWE/CAPEC sources, licenses; raw data in git-ignored ops/knowledge-corpus/ |
