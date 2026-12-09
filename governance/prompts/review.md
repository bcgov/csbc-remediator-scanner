# Review method
Follow these steps for each finding.
1. Quote the `description`, `evidence` and `location` from the finding file in `knowledge/apps/<app>/discovered/`.
2. Open the code at that location in the fork. Quote the current lines.
3. Check if the defect in the quote is still reachable. Answer yes or no.
4. Check if the diff changes a path that the finding names. Answer yes or no.
5. Give one result: fixed, partial or not-fixed. List each accepted gap.
6. Give one class: TP, FP, FN or TN. Add a reason. The reason cites code, a test or a document. Use pipeline/06_recheck/references/classification.md.

WARNING: Do not trust the issue state, the PR title or the evidence files. Trust only the current code.
