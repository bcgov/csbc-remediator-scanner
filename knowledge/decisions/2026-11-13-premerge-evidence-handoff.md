---
type: decision
tags: [verification, run-records, recipes, workflow, development]
updated: 2026-11-13
source: user-requested owner-side implementation on local dev
---
# Pre-merge evidence and recipe handoff

Status: implemented as a local contract on `dev`; the verifier is not integrated.

The user asked the project owners to proceed with independent work while Kaegan
updates PR #2. The owner-side slice defines app recipe templates and a
machine-readable baseline/candidate result envelope. It uses the existing run
recorder's evidence path, SHA-256, and byte-count fields; it does not duplicate
the JSON result in event summaries.

Stage 05 may attach exact baseline, candidate, and pair-result JSON files to the
patch evidence and PR check artifact after the verifier is integrated and the
run is authorized. The pair comparison is evidence, not a final fixed verdict.
Stage 06 remains a fresh post-merge recheck against the merged revision.

The current run recorder stores approval claims and references; it does not
authenticate an approver. Do not enable unattended application-target checks
until a trusted coordinator authenticates a scoped grant and the verifier
validates it. This change adds no executor, signature service, Garage workflow,
or target-action permission.

The user authorized the local contract and template work in this development
conversation. A formal `REQUEST_CHANGES` review was submitted to PR #2 at head
`edae83a`, asking for current-head synthetic demos, visible evidence, regression
coverage for the review findings, and continued disabled unattended approvals.
The PR remains unmerged; the request does not accept or execute its code.
