# Classification: TP, FP, FN, TN

Layer 3 reference. Stage 06 uses it. It stays the same between runs.

Write one class per finding. Each class has a reason. The reason cites a line of code, a test, or a document. No class without a reason.

| Class | Meaning | Example reason |
|---|---|---|
| TP (true positive) | reference assessment flagged it and it is real | On the old code the test with `<b>x</b>` failed (7 of 8) |
| FP (false positive) | reference assessment flagged it and it is not real | A placeholder, commented-out code, or a control that blocks it. Quote the control. |
| FN (false negative) | It is real and reference assessment did not flag it | Found while checking. Quote the line. Never invent one. |
| TN (true negative) | reference assessment did not flag it, and you checked: no problem | An `[innerHTML]` that gets a constant, not user data |

## Rules
- A finding that was real but whose location moved is TP. Say that the baseline changed.
- A mitigating control lowers the impact. It does not make a finding FP, unless the defect cannot be reached.
- Code that is commented out, a placeholder, or a test fixture can be FP. Quote the line that shows it.
- FN and TN count only what you checked. List the scope of the check. If the scope is narrow, write "not a full review".
- Show two tallies side by side. Class tally (TP, FP, FN, TN) says how good reference assessment was. Result tally (fixed, partial, not-fixed) says how good the fix was. They answer different questions.

## Report format
| Class | Item | Reason |
|---|---|---|
| TP | <finding id> | <reason> |
Tally: TP n, FP n, FN n (scope), TN n.
