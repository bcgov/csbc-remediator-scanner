# Writing style: ASD-STE100 (Simplified Technical English)

Use this for every instruction and report. It removes ambiguity.

## Rules
1. Write short sentences. Maximum 20 words for a step. Maximum 25 words for a description.
2. One action in each sentence.
3. Use the active voice. Write "The test fails", not "The test is failed".
4. Use the imperative for steps. Write "Run the test".
5. One topic in each paragraph. Maximum 6 sentences.
6. One word has one meaning. Pick one term and keep it (for example "finding", not "issue" and "vulnerability" together).
7. Use simple tenses: present, past, future. Avoid "-ing" forms as verbs.
8. Use articles (the, a). Do not drop them.
9. Do not use phrasal verbs or idioms. Write "start", not "kick off".
10. Put a warning before the step it applies to.
11. Give numbers as digits and add the unit.

## Example
- Bad: "It would be good if the encoding was verified by running the tests that were written."
- Good: "Run the tests. Check that the output is encoded."

## Target
Aim for about 80% compliance. Do not break clarity to follow a rule.
- Keep technical terms (finding, fork, slice, SARIF). Do not replace them.
- Keep code, file names and quotes as they are.
- A table or a list can use short fragments.

## Check before you finish
- Does any sentence have more than 20 words? Split it.
- Does the same thing have two names? Keep one.
