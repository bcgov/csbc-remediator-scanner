# Stage 02: Spec

## Inputs
| Layer | File | Why |
|---|---|---|
| 3 | ../../governance/rules.md | Global rules |
| 3 | ../../governance/prompts/ste.md | Writing style |
| 4 | ../01_triage/output/<app>/<run>/<triage-revision>/brief.md | Chosen finding and verified triage |
| 4 | ../00_discover/output/<app>/<run>/<discover-revision>/evidence/<finding-id>-original.md | The one finding's immutable original, in full |

## Process
0. Stop and tell the user if the triage output is missing or unverified, the owner is not named in `knowledge/apps/<app>/index.md`, or the finding is missing. Pending human acceptance alone is not a blocker. Do not guess.
1. Take one finding.
2. Write the acceptance criteria. Each criterion is testable and has an ID: `<finding-id>-AC1`, `AC2`.
3. Cover the whole `description`. Compare your criteria to it line by line.
4. Cover the whole finding. If a part must be left out, record it as a proposed
   gap with a reason and a follow-up. Stop for the owner's material scope decision.
   Use "Accepted gaps" only after explicit owner acceptance.
5. Name the test that will prove each criterion. If no test exists, name the test to add.
6. List the paths the fix must touch.

## Outputs
- output/<app>/<run>/findings/<finding-id>/<revision>/spec.md
- output/<app>/<run>/findings/<finding-id>/<revision>/summary.md (max 15 lines, excluding Handoff)
- Use ../../tools/stage-outputs.md for exclusive writes and exact input digests.
  Inputs must share app/run/mode/scope. Keep historical criterion IDs unchanged.
  Full criterion identity includes app, finding ID, spec revision, and AC ID.
  Never overwrite or fall back to a legacy output.

## Verify
- Every sentence of the original description maps to a criterion or an explicitly accepted gap.
- Hand off per ../../CONTEXT.md. An unapproved scope gap is still a gate.
