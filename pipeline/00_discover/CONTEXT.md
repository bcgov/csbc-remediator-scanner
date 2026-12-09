# Stage 00: Discover

This stage supports two assessment modes. Running-application mode is the
default and does not require source code. Source-only mode requires the user's
explicit selection. Reference assessments in `benchmark/<app>/` are never an
input to this stage. They score results only (see `evaluation/plan.md`).

## Inputs
| Layer | File | Why |
|---|---|---|
| 3 | ../../governance/rules.md | Global rules and the one permission gate |
| 3 | ../../governance/prompts/ste.md | Writing style |
| 3 | ../../knowledge/apps/<app>/index.md | Owner and residuals; stop if no owner is named |

`pipeline/` owns workflow order and handoffs. Before each capability call, run
the pre-call scope check in `governance/rules.md`.

## Permission
Permission is the single "Authorize all" gate in `governance/rules.md`. Assess
only a non-production target that holds synthetic data. Source-only mode sends
no network request; it reads only the approved repository, revision, and source
paths.

## Guided onboarding
The agent prepares the technical details; the human reviews one short proposal.

1. Begin with the exact target the user supplied. Match permitted local
   application facts and name the relevant evidence. Generate the app, run, and
   check IDs. Propose the scan modes, methods, and checks the agent will run.
   Respect any limit the user already gave. Do not ask the user to design IDs
   or technical details.
2. Search `knowledge/apps/<app>/recipes/` for a recipe marked `reviewed`.
   Ignore candidate and unreviewed recipes. If none exists, prepare an
   `agent-generated, unreviewed` candidate from verified evidence and domain
   knowledge. Do not write it into active Knowledge.
3. Ask only for genuinely missing facts, such as the responsible person or the
   permitted data. Explain each question in plain language. Do not invent an
   owner or a data classification.
4. Present one short proposal and get the "Authorize all" click. After the
   click, run without a further per-test question for that application.

## Authorization attribution
Record "Authorized by" as the actual human decision-maker and "Executed by" as
the CSBC Remediator Scanner. Link the actual decision source and the
approved scope in the Knowledge decision and the discovery brief. Never name the
agent or the LLM as the human authorizer. A user name or OS account alone is not
proof of target authority. An operator's consent does not replace a
registered-owner approval; if they are the same person, one decision covers both.
Authorization is not owner acceptance of an assessment output.

## Process
1. Select exactly one mode. Running-application mode is the default. Use
   source-only mode only after the user explicitly selects it. Treat a request
   for both as two separately scoped modes.
   Assign a new random 32-character lowercase hexadecimal run ID before taking
   any target action. Bind it to this app, mode, owner, and scope. Do not reuse
   a launcher session ID or inherit another run's permission.
2. Confirm an owner exists in `knowledge/apps/<app>/index.md`. If no owner is
   named, stop and ask.
3. Before the first network request, run `tools/recon.sh` and follow the
   host-safety stop rules in `governance/rules.md`.
4. Run the approved scan modes, methods, and checks against the authorized
   non-production target. Do not use a production target or production
   credentials.
5. In source-only mode, read only the approved source and related documentation.
   Do not contact application endpoints or run the application.
6. Map the evidence available in the selected mode. For source, examine entry
   points, input flows, auth/authz, secrets in reachable code, dependencies,
   deployment configuration, and logging. For a running target, map routes,
   methods, headers, and behavior. Label evidence by method and limitations.
7. Record candidate hypotheses with evidence and status. A scan alone does not
   confirm a vulnerability.
8. Do not compare against reference assessments. Scoring against `benchmark/`
   happens outside this stage.
9. Write confirmed findings to `knowledge/apps/<app>/discovered/<short-id>.md`
   with id, title, severity and reasoning, component, location, evidence, date,
   and `source: self-discovered (00_discover)`. Do not call a hypothesis
   confirmed without sufficient evidence.
10. State blocked, inconclusive, disproven, and not-tested hypotheses plainly in
    the brief. Do not quietly drop a hypothesis.
11. Record the delivery and check ledger. Use the ID from step 1. Read
    ../../tools/stage-outputs.md before writing a new delivery. Omit secrets and
    raw sensitive traffic. Mark unavailable measurements explicitly.

## Outputs
- `output/<app>/<run>/<revision>/brief.md` records mode, scope, hypotheses and
  status, check IDs and ledger, evidence pointers, and limitations.
- `output/<app>/<run>/<revision>/summary.md` gives a summary in at most 15 lines,
  excluding its structured Handoff.
- `output/<app>/<run>/<revision>/evidence/<finding-id>-original.md` retains the
  confirmed original and its knowledge provenance for this scan.
- Revisions are `r0001` through `r9999`. Write only with the bounded artifact
  capability. Never overwrite a verified delivery or write legacy paths.
- `knowledge/apps/<app>/discovered/<short-id>.md` holds one file per confirmed
  finding. Preserve its history; link new scan evidence rather than replacing an
  earlier original. Full identity is `(app, finding-id)`.

## Verify
- The output records the selected mode and the authorized target and scope.
- Every confirmed finding has a matching file under
  `knowledge/apps/<app>/discovered/`.
- Every hypothesis has a status and evidence or a clear reason it was not tested.
- For source-only mode, no application endpoint was contacted and no dynamic
  test or application execution occurred.
- The Handoff and exact evidence digests bind this app/run/mode/scope. No
  historical finding is claimed as newly scanned without current evidence.
- Hand off per ../../CONTEXT.md.
