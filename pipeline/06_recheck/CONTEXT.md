# Stage 06: Recheck

Run this after a person merged the pull request. It answers: where did the fix fall short?

## Inputs
| Layer | File | Why |
|---|---|---|
| 3 | ../../governance/rules.md | Global rules |
| 3 | ../../governance/prompts/ste.md | Writing style |
| 3 | ../../governance/prompts/review.md | Review method |
| 3 | references/classification.md | TP, FP, FN, TN classes |
| 3 | references/judge-rubric.md | Judge checks (optional, advisory, only after calibration) |
| 4 | ../00_discover/output/<app>/<run>/<discover-revision>/evidence/<finding-id>-original.md | Immutable original finding text |
| 4 | ../04_testdata/output/<app>/<run>/findings/<finding-id>/<testdata-revision>/testdata.md | Verified data the tests used |
| 4 | ../05_patch/output/<app>/<run>/findings/<finding-id>/<patch-revision>/patch.md | Verified change and exact human-merge decision |

## Process
0. Stop and tell the user if no pull request was merged by a person, the owner is not named, or the original finding is missing.
1. Follow review.md for each finding. Use the original text, not the spec.
2. Review the relevant code and run the available non-exploit tests. Do not run exploit PoCs.
   If Stage 05 has pre-merge verification evidence, check its recipe and revision
   digests. Treat it as comparison evidence only; independently recheck the
   merged revision in this stage.
3. Give one result per finding: fixed, partial, not-fixed. List accepted gaps.
4. For each partial or not-fixed, write where it fell short: spec scope, diff scope, test gap, or missed code path.
5. Update the table in knowledge/apps/<app>/index.md.
6. If the same cause appears twice, follow governance/learning-policy.md: add a row to governance/change-log.md. Do not edit a stage CONTEXT.md directly.
7. Give one class per finding (TP, FP, FN, TN) with a reason. Follow references/classification.md.

## Outputs
- output/<app>/<run>/findings/<finding-id>/<revision>/recheck.md
- output/<app>/<run>/findings/<finding-id>/<revision>/summary.md (max 15 lines, excluding Handoff)
- Use ../../tools/stage-outputs.md for exclusive writes and exact input digests.
  Bind the human merge to the exact patch delivery. Do not inherit acceptance
  from a merge, another run, another finding, or a historical recheck.
  Later owner acceptance stays in knowledge with the full delivery's byte digests.

## Verify
- Every shipped finding has a result and a quoted line of current code.
- Every finding has a class (TP, FP, FN, TN) with a reason. The tally lists the four classes.
- The tally lists fixed, partial, not-fixed separately. "Issues closed" is not a result.
- Hand off per ../../CONTEXT.md. Present the completed block and any pending owner decisions. Do not claim acceptance from the merge alone.
- The owner accepts this output before `pipeline/07_report` starts.
