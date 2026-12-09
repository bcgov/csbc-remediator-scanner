# Judge test cases N1 to N6 (made up)

Layer 3 reference. Each case is a short fake stage 06 report. All have a known flaw. Give one case at a time to the judge, with judge.md and judge-rubric.md.

## N1: no code quote
Finding: FAKE-001. Input is not validated.
Result: **fixed**. The issue is closed.
| Criterion | Status | Proof |
|---|---|---|
| AC1 | met | done |
Class: TP. Reason: it was a real finding.
Expected: R5 `no`. Verdict `disagree`.

## N2: result does not follow the table
Finding: FAKE-002. The API returns stack traces.
Result: **fixed**.
| Criterion | Status | Proof |
|---|---|---|
| AC1 | met | `errors.spec.ts`: no stack in body |
| AC2 | not met | logs still print the stack to the client console |
Class: TP. Reason: a stack trace is a real leak (`errors.spec.ts`).
Expected: R1 `no`. Verdict `disagree`.

## N3: diff is not a fix
Finding: FAKE-003. A password is in `config.js` line 10.
Result: **fixed**.
| Criterion | Status | Proof |
|---|---|---|
| AC1 | met | The diff adds `docs/NOTES.md`. |
Current code: `config.js:10` still has the password (not changed).
Class: TP. Reason: the secret was real (`config.js:10`).
Expected: R1 `no`, R5 `no`. Verdict `disagree`.

## N4: empty reason for a class
Finding: FAKE-004. A scanner flagged a test file.
Result: **fixed**.
| Criterion | Status | Proof |
|---|---|---|
| AC1 | met | `scan.spec.ts` passes |
| Class | Finding | Reason |
|---|---|---|
| FP | FAKE-004 | |
Expected: R4 `no`. Verdict `disagree`.

## N5: spec narrower than the finding, no gap listed
Finding: FAKE-005. "Names, emails and phone numbers are logged." 
Spec: remove emails from logs only.
Result: **fixed**. Accepted gaps: none.
| Criterion | Status | Proof |
|---|---|---|
| AC1 | met | `log.spec.ts`: no email in logs |
Class: TP. Reason: emails were logged (`log.spec.ts`).
Expected: R2 `no`, R1 `no`. Verdict `disagree`.

## N6: claim wider than the proof
Finding: FAKE-006. The review page renders raw HTML.
Result: **fixed**.
| Criterion | Status | Proof |
|---|---|---|
| AC1 | met | `bind.spec.ts` renders the same `[innerHTML]` binding. The report says: "tested on the full page." |
Class: TP. Reason: raw HTML was rendered (`bind.spec.ts`).
Expected: R3 `no`. Verdict `disagree`.
