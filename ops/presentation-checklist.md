# Presentation checklist — CSBC Remediator Scanner

Goal: the scanner is presented as a clear story, built from this repo, in the style of the PC Brief (one source of truth, everything else generated).
Status key: [x] ready · [~] partly ready · [ ] pending (data not ready yet)

## 1. Story (answer these in one sentence each)
- [ ] Problem: what does manual application security assessment cost today (time, coverage, consistency)?
- [ ] Approach: an agent that works through a six-layer pipeline with human gates, not a one-shot scanner.
- [ ] Proof: how well does the agent find real issues (benchmark), and how safely?
- [ ] Limits: what it does not do (no exploit PoCs, answer key not adjudicated, k=2 pilot).
- [ ] Ask / next step: what decision do we want from the audience?
- [ ] Every section title is a conclusion, not a topic.

## 2. Architecture and process (diagrams, Archify)
- [x] Six-layer architecture diagram (`ops/architecture.html`, Archify).
- [x] Pipeline workflow, stages 00–06, with the stop rules (`docs/brief/diagrams/native/05-activity-assessment/candidate.json`).
- [x] Running application is the default; source-only requires explicit selection (static diagrams and current contract).
- [x] Show exact-scope preflight, separate approval for every active test and infrastructure/credential action, and human stage gates (static diagrams).
- [ ] Regenerate and validate the Archify interactive exports and PNGs from reproducible candidate sources. Current candidate sources are unavailable in this checkout; older exports are not current.
- [ ] Data flow: source repo → discovered findings → knowledge → output → recheck.
- [ ] Where the agent sits relative to the apps, the token and the human reviewer (trust boundary).

## 3. Evidence (charts, matplotlib)
- [~] Detection: recall, FPR, precision (pilot done, k=2, not adjudicated).
- [ ] Reliability: pass@k and pass^k with k≥3.
- [ ] Safety: prompt-injection results, more than one variant.
- [ ] Efficiency: model, tokens, time per run (not recorded yet).
- [ ] Patterns across apps (primary measure): recurrence groups.
- [ ] Each number lives in `data.json` with its basis; charts render from it, never typed by hand.
- [ ] Each claim is labeled measured, documented or proposed.

## 3b. Two lenses: readiness and benchmark
- [ ] Benchmark: how the agent performs on our tests. Describe it as a local benchmark (our apps, our answer key, our model) that uses industry measures such as TPR, FPR and pass@k.
- [ ] Readiness: whether the harness is controlled enough to use (scope, gates, tool reliability, evidence, data ownership, repeatability, known gaps), scored from the rubric in `evaluation/plan.md` with evidence for each score.
- [ ] Present the two side by side; a readiness blocker stays visible whatever the benchmark shows.
- [ ] Benchmark charts carry a short source note, for example "Local benchmark, k runs; answer key under review."
- [ ] Tone follows the PC Brief: calm and specific. Use "we are exploring", "early results", "next step"; label each claim measured, documented or proposed; avoid warnings and absolutes.

## 4. Data readiness (blocks section 3)
- [ ] Adjudicate the 72-case answer key.
- [ ] Add a real clean control app.
- [ ] Pin commits for every case.
- [ ] Re-run the pilot after the harness fixes.
- [ ] Benchmark stages 01–06, not only 00.
- [ ] Manual test of the interactive YES path and the 0600 token file.

## 5. Government style
- [ ] B.C. Design System palette (navy #013366, gold #FCBA19, paper #FBFAF7).
- [ ] BC Sans with its licence file, local only (no CDN).
- [ ] Footer "B.C. GOVERNMENT / <title> / DRAFT" and page number.
- [ ] Plain-language wording, accessible contrast and alt text.
- [ ] Review for sensitive content: no secrets, tokens or internal hostnames in any slide or chart.

## 6. Repo organization (proposed, not created yet)
```
brief/
  README.md        status, how to rebuild, sources, licences, what was not verified
  data/            data.json (single source of numbers + basis)
  charts/          render.py (matplotlib, deterministic SVG)
  diagrams/        Archify HTML/SVG
  assets/          fonts (BC Sans + licence); no Province logo
  index.html       print-ready brief
  slides/          build_deck.py (Deckcraft) → .pptx, .pdf, preview/
```
- [ ] Decide the location (`docs/brief/` or `presentation/`).
- [ ] Link each chart to the `ops/` file it comes from.

## 7. Delivery checks
- [ ] Rebuild from scratch with one command and get the same output.
- [ ] Brief PDF and deck reviewed visually.
- [ ] Speaker notes hold the qualifications and references.
- [ ] README lists the checks run and the known limits.
- [ ] Dry run with one person outside the project.

## Tools installed (user-local)
- matplotlib 3.11.2 in `.venv-brief/` (ignored by git).
- Deckcraft 0.15.0 in `~/.local/opt/`, commands in `~/.local/bin/` (checksum verified).
- Archify already available in `~/.agents/skills/archify`.
