<!-- csbc-remediator-scanner run-report v1 -->
### Run results for synthetic-lab at revision aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa

**Confirmed fixture result present: 1 scenario(s) confirmed. A fixture result is not an assessment verdict. Also: 1 not reproduced, 3 inconclusive, 1 finding(s) still candidate or triaged. 1 item(s) were not run; see the Not run list. Approvals on this run are placeholders, not authorization.**

Ran by fixture-operator on 2026-11-16. Run `fixture-run-1`.

**Scenarios: `synthetic-browser`** (`test/verification-pilot/run_browser_demo.sh`) -> exit 0

| Scenario | Status | Expected | Reason | Target | Evidence |
|---|---|---|---|---|---|
| baseline | `confirmed` | ✅ matches expected (`confirmed`) | none | not recorded | [results/baseline.json](evidence/results/baseline.json) |
| candidate | `not_reproduced` | matches expected (`not_reproduced`) | none | not recorded | [results/candidate.json](evidence/results/candidate.json) |
| offscope | `inconclusive` | matches expected (`inconclusive`) | none | not recorded | [results/offscope.json](evidence/results/offscope.json) |
| bad-control | `inconclusive` | matches expected (`inconclusive`) | none | not recorded | [results/bad-control.json](evidence/results/bad-control.json) |
| redirect | `inconclusive` | matches expected (`inconclusive`): redirect cannot produce a passing verdict | `out_of_scope_request` | not recorded | [results/redirect.json](evidence/results/redirect.json) |

**Findings**

| ID | State | Severity | Title | Evidence | Anchors |
|---|---|---|---|---|---|
| VULN-001 | `candidate` | not recorded | Synthetic reflected input finding | [results/baseline.json](evidence/results/baseline.json) | `app/routes.py#L10` |

**Not run**

- application demo: The required repository is not accessible to the operator.

**Limits and disclaimers**

- Approvals marked as placeholder are placeholder values. They are not attestations and not real authorization.
- This report is not an assessment verdict, an attestation or an owner approval.
- This report is not an OWASP or CWE certification. It does not state that any scanner ran, except for the tools that have a scenario in the table above.
- A tool signal or a candidate is not a confirmed finding.
- Approvals recorded: `lab-approval` (placeholder).

**Remaining**

- [ ] Application demo output from the repository owner
- [ ] Follow-up items for the next pull request (optional)

Evidence: 5 file(s). Evidence digest `4c3cd3a7676c34f9b8e4154a93d72e7bcfc836cfb301d5f4bcdedeef046de1cb`.

Report digest `5cacdf32613c9a983655af23dd44522c538098c4732d54b286ea560b060d3c3a`
