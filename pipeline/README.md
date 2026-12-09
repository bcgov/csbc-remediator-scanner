# Workflow layer

Stage CONTEXT.md files own inputs, outputs and handoffs.
This index is navigation, not another workflow authority.

| Stage | Contract | Purpose |
|---|---|---|
| 00_discover | [Instructions](00_discover/CONTEXT.md) | Running-application discovery by default; source-only requires explicit selection |
| 01_triage | [Instructions](01_triage/CONTEXT.md) | Review and prioritize findings |
| 02_spec | [Instructions](02_spec/CONTEXT.md) | Testable acceptance criteria |
| 03_plan | [Instructions](03_plan/CONTEXT.md) | Verifiable slices and budget |
| 04_testdata | [Instructions](04_testdata/CONTEXT.md) | Synthetic fixtures and benign controls |
| 05_patch | [Instructions](05_patch/CONTEXT.md) | Tested changes in the approved fork; never merge |
| 06_recheck | [Instructions](06_recheck/CONTEXT.md) | Assess the merged change against the original finding |
| 07_report | [Instructions](07_report/CONTEXT.md) | Publish the final evidence-linked report; optionally open a report PR |

## Current output organization

New outputs use `output/<app>/<assessment-run>/<revision>/` in 00/01/07 and
`output/<app>/<assessment-run>/findings/<finding-id>/<revision>/` in 02-06.
Each stage contract defines its exact filenames and inputs. See
[artifact capability](../tools/stage-outputs.md) for exclusive writes and
digest-bound handoffs. The assessment ID is distinct from the launcher session ID.
Historical shared and app-only outputs stay in place. Do not move, rewrite,
rename, or automatically reuse them as inputs to a new assessment.

Stage instruction changes follow the human publication process in
[learning-policy.md](../governance/learning-policy.md). The owner explicitly
authorized this app/run contract-editing exception on 2026-11-05; see
[decision](../knowledge/decisions/2026-11-05-output-isolation.md).
This update does not change stage order. Development handoffs follow
the verified-output and pending-acceptance record in [routing](../CONTEXT.md).
Action permissions and the human merge gates remain separate.
See the [product review](../test/reports/product-review-2026-11-03.md) for
the proposed app/run isolation and acceptance criteria.

The final report stage starts only after the owner accepts `06_recheck`. It
always writes a local report first; an optional pull request requires an
approved destination and publication scope. Findings and evidence stay in
this repository unless governance and explicit approval permit otherwise.
