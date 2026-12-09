# Stage 07: Report

Produce the final, developer-facing report after a person accepts the output
from `06_recheck`. The report uses an OWASP-style structure. It is not an
OWASP certification, scan attestation, or claim that a particular scanner ran.

## Inputs
| Layer | File | Why |
|---|---|---|
| 3 | ../../governance/rules.md | Scope, publication and data rules |
| 3 | ../../governance/prompts/ste.md | Writing style |
| 3 | ../../knowledge/apps/<app>/index.md | Owner, application context and residuals |
| 4 | ../00_discover/output/<app>/<run>/<discover-revision>/brief.md | Verified mode, scope, original snapshots, hypotheses and limits |
| 4 | ../06_recheck/output/<app>/<run>/findings/<finding-id>/<recheck-revision>/recheck.md | Explicitly selected verified and owner-accepted rechecks |
| 4 | ../06_recheck/output/<app>/<run>/findings/<finding-id>/<recheck-revision>/summary.md | Matching summaries bound by exact acceptance decisions |

If a required source is missing, unaccepted or inconsistent, stop and report
the gap. Do not reconstruct evidence from benchmark material or claim that
unavailable evidence exists.

## Process
1. Confirm the application owner accepted every selected `06_recheck` delivery
   for this app/run. Read ../../tools/stage-outputs.md. Validate the exact
   recheck artifact set and its knowledge acceptance decision. A merge, passed
   checks, or acceptance from another revision does not meet this gate.
2. Ask whether to produce the local report only or also open a pull request.
   The local report is always the canonical deliverable.
3. Use only confirmed findings and evidence from the inputs. Keep each claim
   linked to its source artifact or exact code location.
4. Include the assessment scope, data classification, methods, dates when
   available, limitations, and tests not run. Do not broaden the approved
   scope or imply that unapproved active tests ran.
5. For each finding, include a stable ID, title, severity and rationale,
   affected component/location, impact, remediation guidance, recheck status,
   and evidence links. Include OWASP/CWE mappings only when supported by the
   evidence; label them as classifications, not proof.
6. Link evidence using repository-relative paths or canonical repository
   permalinks that resolve for the intended reviewer. Verify every link and
   anchor. Never invent URLs, commit IDs, line numbers or evidence.
7. Remove secrets and unnecessary personal or production data. Prefer
   redacted excerpts and links to access-controlled evidence. Do not copy
   findings or evidence into a fork PR; follow `governance/rules.md`.
8. If the owner requests a pull request, confirm its exact repository, base
   branch and audience. Stop if the repository is a fork or publication would
   violate governance. Get explicit approval before pushing or opening the PR.
   The PR must link to the canonical report and must not expose restricted
   details.
9. Record whether the report was local-only or published, and include the PR
   URL only after GitHub confirms it. Never merge the PR.

## Outputs
- `output/<app>/<run>/<revision>/report.md` — OWASP-style final report with evidence links.
- `output/<app>/<run>/<revision>/summary.md` — report status and publication details,
  at most 15 lines excluding Handoff.
- Write exclusively with the bounded artifact capability. Do not overwrite or
  fall back to legacy global rechecks. Aggregate only the explicit accepted input
  set; do not create another authoritative findings or result database.
- Optional pull request containing only approved report material or a safe
  pointer to the canonical report.

## Report structure
1. Title, application, report date and assessment mode.
2. Executive summary and overall status.
3. Scope, data classification, constraints and methodology.
4. Findings table with IDs, severity, status and evidence links.
5. Finding details: description, impact, affected location, evidence,
   remediation recommendation and recheck result.
6. Validation performed, tests not run, limitations and residual risks.
7. References and evidence index.

## Verify
- The owner accepted `06_recheck` before this stage started.
- Every selected recheck shares app/run/mode/scope and has an exact owner
  acceptance decision. Zero confirmed findings require a separate owner closure
  decision; do not fabricate remediation or an accepted recheck to start 07.
- Every reported finding maps to an accepted finding record.
- Every evidence link resolves for the intended reviewer and supports the
  associated claim.
- Scope, limitations, test status and remediation status match their sources.
- No benchmark data, secrets, or unauthorized personal/production data appear.
- A PR exists only if its destination and publication were explicitly approved;
  no PR was merged.
