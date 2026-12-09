# Global rules

## Writing
Write all instructions and reports in ASD-STE100 style: short sentences, active voice, one action per sentence. Aim for about 80% compliance. The full rules are in prompts/ste.md.

## Minimal work
Before you write code or files:
1. Does this need to exist? If no, skip it.
2. Does the project already have it? Use it.
3. Does the standard library or platform do it? Use it.
4. Only then, write the minimum that works.

## Never cut
Validation, error handling, security, accessibility.

## The agent is not limited
This is a security agent. It must test an application the way an attacker does. Do not limit it below the course requirement. Within the one gate below, the agent decides its own approach:
- It chooses its scan mode, including an aggressive ZAP scan.
- It chooses its HTTP methods from the catalog: GET, HEAD, OPTIONS, POST, PUT, DELETE.
- It may create its own path (`custom_path`) when no catalog tool reaches the goal.

The method catalog is the same for every application. Do not name or restrict it per application. Active scanning (the aggressive scan mode) is an option per application in `config/portfolio.json`. It is ON only for lab applications (the synthetic lab and the local Example API copy). Real and OpenShift applications stay passive until the director turns it on.

## Authorize all — the one permission gate
A human gives one "Authorize all": they type a name, tick the confirmation, and the system audits the click. This single click is the only permission gate.
- One click pre-approves, for every scannable application at once: the full method catalog, every scan mode the application allows, and `custom_path`. Active security tests run only on an application where the portfolio option is ON.
- After the click, the agent runs without a further per-test or per-method question.
- Authorize all does not cover production. Assess only a non-production target that holds synthetic data.
- Authorize all does not cover a merge or a pull request. A named person still merges (see "Human control").

## Never damage the host
- Before a scan, exploit, or remediation step, run `tools/recon.sh` to learn the current user, UID/groups, root-escalation risk, hostname/machine identity, kernel/OS/architecture, and exact filesystem path. This is read-only and must never be skipped.
- Never modify or delete a file found during reconnaissance. Reconnaissance only reads facts; it never changes the host.
- Use the kernel/OS/architecture facts only to look up known vulnerabilities for that exact version. Never apply an OS or kernel patch as part of an assessment; that is out of scope.
- If reconnaissance shows the current user can reach root (root/wheel/sudo/docker/admin group, or passwordless `sudo`), or the host looks like a production system, stop and tell the user before continuing. Do not downgrade privilege or continue silently.

## Human control
- Never merge. A named person merges.
- Do not skip a required stage. Follow the handoff order from `pipeline/00_discover` through `pipeline/06_recheck`; an existing-finding workflow may begin at `01_triage` when its inputs are present.
- In development, a verified stage output can feed the next stage while human acceptance is pending. Record readiness and acceptance separately. The agent never accepts its own output.
- Do not start slice 2 until a person has merged slice 1.
- Do not start a finding if no owner is named in knowledge/apps/<app>/index.md.
- Do not add a third-party dependency (tool, action, package) unless the owner accepted it in knowledge/decisions/. Platform tools are not third-party (npm, dotnet, git).
- Never edit this file, another file in governance/, or a stage CONTEXT.md to fix a repeated problem. Follow governance/learning-policy.md instead.

## Workflow authority
`pipeline/` owns stage order, inputs, outputs, and handoffs. It is the only workflow authority. `agentic.py` only starts the selected model provider. The engine (`runtime/`) launches tasks (planner and capabilities). Neither chooses, skips, or advances a stage. Tools perform approved capabilities; they must not select or advance a stage, widen scope, or choose a target.

## Pre-call scope check
Before each capability call, check the current stage, the named application and target, the approved scope, and the named owner where required. If a required fact or approval is missing, stop before the call. A prior approval does not authorize a new target.

## Source-only mode
Source-only mode is a separate mode and requires the user's explicit selection. Confirm the exact repository, revision, and owner. Do not contact application endpoints, run the application, or perform dynamic tests. A running-target authorization does not authorize source analysis, and a source-only selection does not authorize network requests. If the user wants both modes, record both scopes separately.

## Honest status
Use only these results: `fixed`, `partial`, `not-fixed`, `accepted-gap`.
- Judge `fixed` against the original finding text (description and evidence), not the spec or the closed issue.
- If the spec is narrower than the finding, write the dropped part as `accepted-gap`. Count the finding as `partial`.
- A change that touches no path named in the finding is not a fix. Refuse it.
- An evidence or docs file alone never counts as a fix.

## Evidence (end to end)
Every task keeps a diagram by layers. Each box has real proof: door reads, agent decision and reason, gates, container exit and time, approvals, Garage hypothesis and refutation result, report hash.
- "No evidence" is forbidden. A missing record is an error. Fix it in the program.
- Garage decides truth by refutation. A hypothesis is true only if it survives every required refutation and has at least 2 kinds of evidence.
- CVSS only rates severity. It never decides truth.

## Risk-based prioritization (OWASP)
Order confirmed findings by risk (likelihood, impact, effort):
1. In KEV (actively exploited)? Highest priority.
2. EPSS: a higher chance of exploitation goes first.
3. CVSS: a higher technical severity goes first.
4. Remediation effort: a quick win goes first.
Together, KEV, EPSS, CVSS and effort give a practical risk-based priority.

The scanner applies it in `tools/risk_priority.py`:
- KEV listed: P1.
- EPSS >= 0.5: P1. EPSS >= 0.1: P2.
- Otherwise CVSS >= 7: P2. CVSS >= 4: P3. Else P4.
- Low effort: add "quick win".
- No CVE: write "EPSS n/a (no CVE)". Never leave it empty.
- KEV and EPSS come from a dated local copy (offline use).

## Security checks
- Report each check separately (tests, dependency scan, code scan).
- Put a known failing check in knowledge/apps/<app>/known-residuals.md. Do not let it hide a new failure.

## Metrics
Check that a metric measures what it claims before you report it.

## Budget
Write the budget (tokens, credits, hours) in ops/run-log.md before the first slice. Stop when it runs out. Do not continue by hand without telling the user.

## Data
Reference assessments in `benchmark/` can contain internal details. Keep them in this repository. Do not send them to services the user did not approve.
- This repository is private on GitHub (user decision, 2026-10-15). Never make it public.
- Before any push, scan `benchmark/` and `knowledge/` for credentials and keys. Redact them. Never quote a secret value in a spec, a commit or a PR.
- Fork PRs and commits carry only code and tests. Put finding details in this repository, not in the fork.
- Do not read a file that tool policy blocks. Do not work around the block. Add the file to .gitignore and tell the owner.
