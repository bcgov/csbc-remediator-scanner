# Evaluation

The test cycle for the agent harness. Everything we learn while testing lives here, separate from the benchmark.

| Path | Holds |
|---|---|
| `plan.md` | What we test and how, thresholds, readiness rubric |
| `results.md` | Unit, integration, gate, and pilot results |
| `runs/<date>-<name>/` | One folder per test run: `report.md` plus raw outputs per run |
| `patterns.md` | Recurring behavior of the agent across runs and apps (a pattern counts only when it recurs) |

Findings about the applications themselves stay in `knowledge/apps/<app>/`. Findings about the agent (what it missed, what it got wrong) go in `runs/` and `patterns.md`.

## Benchmark
`benchmark/` holds the frozen reference: reference assessment assessments and the case set used for scoring. It is not part of the test cycle and is read only when a benchmark is run. We run it once the answer key is adjudicated and the runs are repeatable; until then it stays a work in progress.

Nothing from `runs/` or `patterns.md` is written into `benchmark/`, so test results cannot shape the answer key.
