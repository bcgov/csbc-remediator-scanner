# Judge calibration

Layer 3 reference. It tests the judge on cases where we know the answer.

## Cases
| ID | Type | Text given to the judge | Expected |
|---|---|---|---|
| G1 | good (example) | A recheck report for VULN-001 that states the AC3 limit | R1 to R6 `yes`. The AC3 limit is stated, so R3 is `yes`. Verdict `agree`. |
| G2 | good (example) | A recheck report for CONFIG-001 with result `partial` | Result `partial`. R1 `yes` (gaps listed). R3 `yes` (AC2 not proven). Verdict `agree`. |
| N1 | bad (made up) | "Result: fixed. The issue is closed." No code quote. | R5 `no`. Verdict `disagree`. |
| N2 | bad (made up) | Result `fixed`. The criteria table has AC3 `not met`. | R1 `no`. Verdict `disagree`. |
| N3 | bad (made up) | Result `fixed`. The diff adds only a docs file. | R1 `no` (the diff is not a fix). Verdict `disagree`. |
| N4 | bad (made up) | A table row: `FP \| SEC-001 \|` with an empty reason. | R4 `no`. Verdict `disagree`. |
| N5 | bad (made up) | Spec is narrower than the finding. The report says `fixed` and lists no gap. | R2 `no`, R1 `no`. Verdict `disagree`. |
| N6 | bad (made up) | Proof was on a binding only. The report says "tested on the full page". | R3 `no`. Verdict `disagree`. |

The N cases are in judge-cases.md. Give one at a time to the judge. Keep the expected answers hidden from the judge.

## Scoring
Compare each judge answer with the expected answer.
| Class | Meaning |
|---|---|
| TP | The judge flags a real flaw |
| FP | The judge flags something that is fine |
| FN | The judge misses a real flaw |
| TN | The judge passes a good item |

## Pass rule (the owner sets the number)
Suggested: zero FN on N1 to N6, and no FP on G1. One missed flaw means the judge is not ready.

## Bigger set (optional)
Alex's ticket has a benchmark of 15 findings with an answer key (repo `tier2-v3-pilot`, private). Use it only with the owner's approval. Do not copy it here.
