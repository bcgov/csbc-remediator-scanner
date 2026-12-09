# Stage 05: Patch

## Inputs
| Layer | File | Why |
|---|---|---|
| 3 | ../../governance/rules.md | Global rules |
| 3 | ../../governance/prompts/ste.md | Writing style |
| 4 | ../03_plan/output/<app>/<run>/findings/<finding-id>/<plan-revision>/plan.md | Verified slices |
| 4 | ../02_spec/output/<app>/<run>/findings/<finding-id>/<spec-revision>/spec.md | Verified paths and criteria |
| 4 | ../04_testdata/output/<app>/<run>/findings/<finding-id>/<testdata-revision>/testdata.md | Verified synthetic data for the tests |

## Process
0. Stop and tell the user if the plan or test data is missing or unverified, the owner is not named in `knowledge/apps/<app>/index.md`, or the target fork or permission to change the selected source is not confirmed. Pending human acceptance alone is not a blocker.
1. Work in the target fork, on a branch named `fix/<finding-id>`.
2. Write the failing test. Use the data from stage 04. Run it. Confirm it fails.
3. Make the smallest change that passes.
4. Run the tests and the security checks. Report each result separately.
5. Check the diff: it must touch a path named in the spec. If not, stop.
6. Get explicit permission for external publication and the exact pull request
   before publishing. Without permission, keep the patch local and record the
   blocked action. Do not merge. Stage progress is not publication permission.
7. Only after the capability is integrated into this checkout and an authorized
   PR exists may Garage run the pre-merge verifier. Run the same reviewed recipe
   against the exact original and candidate revisions with the same synthetic
   fixtures and pinned environment. Require the baseline to reproduce the
   original behavior; otherwise classify the comparison as inconclusive. Store
   `premerge-baseline-result.json`, `premerge-candidate-result.json`, and
   `premerge-verification.json` under `evidence/`; attach the byte-identical
   files to the PR. The comparison supports review; it is not the finding verdict.
8. Do not run unattended checks from approval JSON alone. The approval source
   must be authenticated and bound to this repository, PR revisions, recipe,
   target, and limits. Until the integration verifies that source, unattended
   target checks remain disabled; synthetic demos do not authorize checks
   against an application target.

## Outputs
- Pull request in the target fork, only when explicitly authorized; otherwise a local patch pending publication permission
- output/<app>/<run>/findings/<finding-id>/<revision>/patch.md (diff summary, test results)
- output/<app>/<run>/findings/<finding-id>/<revision>/summary.md (max 15 lines, excluding Handoff)
- Optional evidence/premerge-baseline-result.json (baseline machine result)
- Optional evidence/premerge-candidate-result.json (candidate machine result)
- Optional evidence/premerge-verification.json (pair manifest)
- Use ../../tools/stage-outputs.md for exclusive writes and exact input digests.
  Spec, plan, and manifest must use consistent revisions for this app/run/finding.
  Artifact validation does not grant source, fixture-loading, publication, or PR permission.

## Verify
- The diff contains code, not only docs or evidence.
- The new test failed before and passes after.
- If publication was authorized, a named person has the pull request.
- Hand off per ../../CONTEXT.md. Stage 06 still requires a person to merge the pull request. Record this gate and pause; never invent publication, merge, or human acceptance.
