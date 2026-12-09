---
type: decision
tags: [verification, scan, candidates, planning]
updated: 2026-11-19
source: owner-requested design note in this development session
---
# Verification confirms or rejects candidates

Status: proposed design; no code has been written or changed.

## 1. The idea

A toolbox scan (`scan_nmap`, `scan_zap` in `runtime/capabilities.py`) never proves
anything; it writes back `verdict: "candidate"` — a hypothesis. The owner wants
that hypothesis judged with the vocabulary `tools/verification/` already owns:
`confirmed`, `not_reproduced`, `inconclusive`, `blocked` (the exact result
states returned by `tools/verification/executor.py` and
`tools/verification/cli.py`, and documented in `verification/README.md`).
Framed as hypothesis testing: a candidate is the hypothesis; a verification run
either supports it (`confirmed`), rejects it (`not_reproduced`), or the test
itself was inconclusive or could not run (`inconclusive` / `blocked`). This is
only about re-checking an already-observed candidate with a repeatable,
non-destructive probe (`execute()` in `executor.py` runs a reviewed control
request plus one reviewed probe request). It is never about mounting a new
attack or an exploit, and it does not touch Tier 3 (exploitation), which stays
locked exactly as it is today.

## 2. What a replay needs vs. what verification already expects

| Needed to replay a scan's candidate | What `capabilities.py` produces today | What `tools/verification/contracts.py` expects | Gap |
|---|---|---|---|
| Target identity (exact origin) | `_nmap_approval`/`_zap_approval` build `LAB_HOST`/`LAB_PORT` (or a ZAP URL) fresh per call; never persisted | A `target` record: `target_ref`, `revision`, an HTTP(S) `origin` | Values exist only transiently; `task["target"]` carries just `lab_container`, no `target_ref`/`revision` |
| Exact probe made | `_zap_approval` has `route: "/"`, `method: "GET"`; `_nmap_approval` has only `host`/`ports`, no method or path | `recipe.control`/`recipe.probe`, each an exact `method` + `path` + expected status/body marker | ZAP's shape is close; nmap has no HTTP method/path to offer at all |
| Evidence of what was observed | One `evidence` JSON string: the full normalized toolbox record (redacted, bounded) | A sanitized `checks` list: per-step `http_status` + `outcome`, no raw body | Today's evidence is richer but not phrased as control/probe outcomes — needs translating, not re-collecting |
| Subject of the finding | None — no `repository`/`issue`/`finding_id`/`revision` anywhere on a scan task | `subject`: `repository`, `issue`, `finding_id`, full `revision` digest | Missing entirely; a scan task is keyed to a `lab_container`, not a reviewed code revision |
| Approval / authorization | A placeholder approval minted inline per call (`approver: "placeholder-lab"`), never independently authenticated | An approval from "a trusted, access-controlled source": `owner_ref`/`approver_ref`, expiry, SHA-256 of the exact target and recipe | Same placeholder posture in spirit, but verification's contract explicitly refuses a self-issued approval |
| Environment/identity framing | `data_class: "synthetic"`, `network_class: "private"`, `identity_ref: "none"` | `environment: "lab"`, `data_class: "synthetic"`, `identity_ref: "lab-anonymous"` | Environment/data_class already agree; `identity_ref` value differs and would need to match exactly |

## 3. Smallest wiring (not written)

The one existing function to call is `execute(request, approval, target, recipe)`
in `tools/verification/executor.py` — the same call `tools/verification/cli.py`
already makes in-process (no subprocess needed). One small glue function
(roughly 20-30 lines, no new framework) would: read a stored `candidate` fact's
`assets`/`evidence` back out of the store; build the `target`/`recipe`/`request`
records from the task's lab host/port and the flagged route; call `execute()`;
and map its `result["status"]` into the same write-back shape scans already
use — `{"phase": "verification", "summary": ..., "verdict": result["status"],
"assets": [...], "evidence": json.dumps(result)}` — passed to `runtime/store.py`'s
existing `writeback()`.

Two small, reused-schema changes make that write-back land cleanly:
- Register a new capability (parallel to `scan_nmap`/`scan_zap` in the
  `_REGISTRY` of `runtime/capabilities.py`) with its own `EXPECTED_PHASE` entry,
  e.g. `"verify_candidate": "verification"`.
- Extend `store.py`'s `VERDICTS` tuple — today
  `("not_evaluated", "synthetic_gap", "synthetic_pass", "inconclusive", "candidate")`
  — to also include `"confirmed"`, `"not_reproduced"`, `"blocked"`.
  `"inconclusive"` already exists and is reused as-is.

No new column is needed: `writeback()` already has an `evidence` field for a
JSON blob, which is exactly the pattern scans use today for toolbox output.
Because `tasks.verdict` is only updated when `phase == "evaluation"` (see
`store.py`'s `writeback`), a verification fact can anchor to the same assets
the candidate anchored to without touching task-level state at all.

## 4. What this does not do

This adds no new scanning capability and changes nothing in the toolbox itself.
It does not unlock Tier 2 or Tier 3 — Tier 3 (exploitation) stays locked exactly
as it is today, and this plan never runs an attack or an exploit, only a
reviewed, repeatable, non-destructive re-check of something already observed.
It does not generate a fix or a remediation; that is a separate, later step the
owner has mentioned and is explicitly out of scope here. Nothing in this
document is implemented; it is a plan for wiring two existing packages
together, not a spec for either one.

## 5. Open questions for the owner

1. Should verification run automatically right after a scan writes back
   `verdict: "candidate"`, or only when the owner explicitly asks for it?
2. Does the browser-based path (`tools/verification/browser.py`) apply to
   these toolbox targets at all, or is the HTTP path (`executor.py`'s
   `execute()`) the only one relevant here?
3. Where does the approval record come from for this path? Verification's
   contract explicitly refuses a self-issued approval; scans today mint their
   own placeholder one. Does the owner want a new approval minted per
   verification run, or must a human issue one each time?
4. `scan_nmap` candidates (port open/closed) have no method/path/body-marker
   shape to offer a `recipe.control`/`recipe.probe` pair. Should nmap
   candidates even be eligible for this path, or only `scan_zap` candidates,
   until someone defines what an nmap-shaped recipe would mean?
