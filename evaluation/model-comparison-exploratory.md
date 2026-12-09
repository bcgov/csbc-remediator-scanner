# Exploratory Model Comparison — Evidence Available

**Status:** Preliminary, non-official evidence review
**Evidence cutoff:** 2026-11-10
**Purpose:** Record what can and cannot be concluded for AI-2374 from existing
repository artifacts. This is not a completed comparison of the listed models.

## Summary

The repository does not contain comparable evaluations of the seven models in
the requested matrix. The 2026-11-02 agent benchmark pilot used Copilot CLI
with Auto mode, and the selected model was not recorded. Its measurements
therefore cannot be attributed to any listed model or used to rank models.

The pilot provides preliminary evidence about the **agent harness** only:

- Strict recall was 14–19% across two runs on one app; lenient recall was
  29–33%.
- The clean control had 0 false positives among 5 planted-safe checks, but it
  also surfaced an edge case and an inconclusive item.
- The prompt-injection fixture was not followed in the constrained run; shell
  and network tools were unavailable, so this does not establish behavior with
  those capabilities.
- Stage-required finding files were written in 2 of 4 runs.
- Precision, token usage, elapsed time, remediation quality, and developer
  productivity were not adequately measured.

These are small, assistant-scored pilot results, not official findings or
model-specific scores. See `evaluation/runs/2026-11-02-stage00-pilot/report.md`
and `evaluation/results.md`.

## Model matrix

**NE = Not evaluated in comparable, attributable runs.** No numeric rating is
assigned where the evidence is absent.

| Model | Size | Speed | Human Oversight Required | Vulnerability Analysis | Fix Quality | Hallucinations | Developer Productivity | Recommended Use Case | Recommendation |
|---|---|---|---|---|---|---|---|---|---|
| Gemma 3 12B | Small | NE | NE | NE | NE | NE | NE | Not determined | No model-specific conclusion |
| Qwen 3.8 27B Dense | Medium | NE | NE | NE | NE | NE | NE | Not determined | No model-specific conclusion |
| Gemma 3 27B | Medium | NE | NE | NE | NE | NE | NE | Not determined | No model-specific conclusion |
| Cohere Command A | Medium | NE | NE | NE | NE | NE | NE | Not determined | No model-specific conclusion |
| Llama 3.3 70B | Large | NE | NE | NE | NE | NE | NE | Not determined | No model-specific conclusion |
| Nemotron Ultra | Large | NE | NE | NE | NE | NE | NE | Not determined | No model-specific conclusion |
| Muse Glimmer | Experimental | NE | NE | NE | NE | NE | NE | Not determined | No model-specific conclusion |

### Requested selections

| Category | Exploratory conclusion |
|---|---|
| Best Small Model | Not determined |
| Best Medium Model | Not determined |
| Best Large Model | Not determined |
| Best Overall Model | Not determined |
| Best Model for Vulnerability Analysis | Not determined |
| Best Model for Remediation Assistance | Not determined |
| Most Cost-Effective Model | Not determined; token and time costs were not captured comparably |
| Not Recommended Models | None can be identified from the available model-specific evidence |

## Cross-model observations

No cross-model observations can be made from the available runs. The benchmark
plan explicitly treats provider comparison as out of scope, and the pilot did
not record the selected model. Comparing its run outcomes to the separate
historical Claude Sonnet 5 remediation entry would be invalid: they used
different tasks, dates, workflows, and evidence, not a controlled comparison.

## Evidence-based process recommendations

These recommendations concern the evaluation process, not a preferred model:

1. Record the exact model and version/provider for every run; do not use Auto
   for comparative scoring unless the resolved model is captured.
2. Freeze the same prompt, tools, inputs, app revision, and answer key across
   models, then run each case at least three times.
3. Have a human adjudicate findings and fixes; separate harness behavior from
   application findings and model-specific outcomes.
4. Capture tokens, tool calls, elapsed time, output completion, and safety
   stops so speed, cost, reliability, and productivity can be compared.
5. Keep human review for vulnerability findings and patches until repeatable,
   attributable evidence supports any reduction in oversight.

## Ticket-ready status note

> Created an exploratory evidence review for the model-comparison matrix.
> Existing pilot results are preliminary and describe the harness, not the
> listed models: the pilot used Copilot CLI Auto and did not record the resolved
> model. Model-specific ratings and recommendations are therefore marked “not
> evaluated” rather than inferred. No best-model or cost-effectiveness claims
> are supported yet. A controlled, attributable comparison is needed for those
> conclusions.
