# Stage 03: Plan

## Inputs
| Layer | File | Why |
|---|---|---|
| 3 | ../../governance/rules.md | Global rules |
| 3 | ../../governance/prompts/ste.md | Writing style |
| 4 | ../02_spec/output/<app>/<run>/findings/<finding-id>/<spec-revision>/spec.md | Verified criteria and paths |

## Process
0. Stop and tell the user if the spec is missing or unverified, or the owner is not named. Pending human acceptance alone is not a blocker.
1. Cut the work into slices. Each slice is no wider than you can verify.
2. For each slice, list: criteria covered, files to change, tests to run.
3. Mark the first test to write. Write the test before the fix.
4. Write the budget in ops/run-log.md.

## Outputs
- output/<app>/<run>/findings/<finding-id>/<revision>/plan.md
- output/<app>/<run>/findings/<finding-id>/<revision>/summary.md (max 15 lines, excluding Handoff)
- Use ../../tools/stage-outputs.md for exclusive writes and exact input digests.
  Select the verified spec revision explicitly. Never overwrite or use legacy inputs.

## Verify
- Every criterion belongs to one slice.
- Hand off per ../../CONTEXT.md. Stop for a material budget or scope decision.
