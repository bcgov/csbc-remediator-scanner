# Judge rubric (stage 06)

Layer 3 reference. The judge uses it. It stays the same between runs.

## Step A: exact checks (no model)
Run these first. A model must not do them.
| Check | How |
|---|---|
| Every code quote exists at the cited line | `git grep -nF` in the fork |
| The diff touches a path named in the finding | `git diff --name-only` against the spec paths |
| The new test failed before the fix | Read the stage 05 notes. Rerun if in doubt. |
| No `bypassSecurityTrust*` or `continue-on-error` added | `git grep` |
| summary.md has 15 lines or fewer | line count |
| No secret pattern | `git grep -lIE 'BEGIN (RSA \|EC \|OPENSSH )?PRIVATE KE[Y]\|AKIA[0-9A-Z]{16}'` |

## Step B: judge items (model)
| Item | Question |
|---|---|
| R1 | Does the result (fixed, partial, not-fixed) follow from the criteria table? Any `not met` criterion or any gap from the finding means the result is not `fixed`. |
| R2 | Does each sentence of the original finding map to a criterion or an accepted gap? |
| R3 | Does the report state each limit where the proof is narrower than the claim? |
| R4 | Does each class (TP, FP, FN, TN) have a reason that cites code, a test or a document? Do FN and TN state the scope? |
| R5 | Does each `met` criterion name a test or quote a line? |
| R6 | Does summary.md say the same as the full report? |

## Trust rule
Do not use the judge until it passes the calibration in judge-calibration.md. Re-run the calibration after each model or prompt change.
