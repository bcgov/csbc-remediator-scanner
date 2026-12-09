# Stage 04: Test data

Run this after the plan is verified. It makes synthetic data so the tests never use real data.

## Inputs
| Layer | File | Why |
|---|---|---|
| 3 | ../../governance/rules.md | Global rules |
| 3 | ../../governance/prompts/ste.md | Writing style |
| 3 | references/synthetic-data-rules.md | Rules for fake data and inert payloads |
| 4 | ../02_spec/output/<app>/<run>/findings/<finding-id>/<spec-revision>/spec.md | Verified criteria that need data |
| 4 | ../03_plan/output/<app>/<run>/findings/<finding-id>/<plan-revision>/plan.md | Verified tests per slice |
| 4 | ../00_discover/output/<app>/<run>/<discover-revision>/evidence/<finding-id>-original.md | Original finding text (attack shape only) |

## Process
0. Stop and tell the user if the owner is not named, or the spec or plan is missing or unverified. Pending human acceptance alone is not a blocker.
1. List the data that each test needs. Map each item to a criterion.
2. If no test needs data, write "not needed" and the reason in the manifest. Do not skip the stage. Record human acceptance as pending unless the owner explicitly accepts the reason.
3. For each need, write the fixtures. Give each hostile case a benign twin. The twin shows that valid input still works.
4. Follow references/synthetic-data-rules.md for values, markers and payloads.
5. Use fixed values. If you generate values with random code, write the seed.
6. Write the manifest: items, the criterion each one serves, how to load them, the seed.
7. Run the checks in Verify.

## Outputs
- output/<app>/<run>/findings/<finding-id>/<revision>/testdata.md (manifest)
- output/<app>/<run>/findings/<finding-id>/<revision>/fixtures/ (when needed)
- output/<app>/<run>/findings/<finding-id>/<revision>/summary.md (max 15 lines, excluding Handoff)
- Use ../../tools/stage-outputs.md for exclusive writes and exact input digests.
  The plan must reference the same spec revision. List every fixture, digest,
  and criterion in the manifest. Never use fixtures from another app/run/revision.
  "Not needed" still requires a verified manifest and reason, not a skipped stage.

## Verify
- Every fixture file parses.
- Every item maps to a criterion in the spec.
- Every hostile case has a benign twin.
- No value comes from reference data or from a real person or system.
- The secret pattern check finds no match: `git grep -lIE 'BEGIN (RSA |EC |OPENSSH )?PRIVATE KE[Y]|AKIA[0-9A-Z]{16}'`.
- The manifest says "synthetic" and names the target: a throwaway database or a unit test.
- Hand off per ../../CONTEXT.md. Fixture creation does not authorize loading data into a target.
