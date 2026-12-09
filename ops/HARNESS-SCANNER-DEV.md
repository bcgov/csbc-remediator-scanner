# HARNESS-SCANNER-DEV: session scanner-dev (read this first after "retoma" as scanner-dev)

Director order, 2026-11-25: "tenemos que hacer esa diff". There are two Claude sessions. This file is for the SCANNER session only.

## Which session am I?
| | scanner-dev session (this file) | ORCHESTRATOR session |
|---|---|---|
| Project | csbc-remediator-scanner (GitHub bcgov/csbc-remediator-scanner-bcgov) | agent-orchestrator (epic csbc-zif) |
| Repo | `<projects>/csbc-remediator-scanner/dev` (branch dev) | `<orchestration>/csbc-remediator-scanner` |
| Owns | the scanner app: engine, Garage build, live proofs, app bugs, app commits | Centro, bin/, Board buttons, HARNESS.md, TEMPLATE-TASK.md, rules |
| Harness | this file | `<orchestration>/csbc-remediator-scanner/HARNESS.md` |

## Hard rules for the SCANNER session
1. Never write in `<orchestration>/csbc-remediator-scanner`: no tasks/, no reports/, no bin/, no fleet.json, no HARNESS edits.
   Running its scripts also writes there (the launchers change bin/fleet.json). Ask the director first.
2. Never use the ORCHESTRATOR session's T-numbers. Clashes already happened: T-131, T-132, T-133.
   Number range for scanner-dev: T-200 and up (director, 2026-11-25).
3. This is the DEV branch: MVP only, smallest change that works. Focus = MVP in DEV. No test work now (director, 2026-11-25: "no quiero los test ahora ... enfoquemonos en MVP").
4. NO NEW TICKETS without the director's explicit OK for that ticket (director, 2026-11-25: "desde ahora tampoco puedes hacer tickets a no ser que YO te de el OK"). Before asking: confirm + reconfirm the evidence and search the Board for duplicates.
5. Same base rules as before: Claude never codes, a ticket first, real evidence, a "NECESITA TU OK" block, plan before launch,
   Copilot agents in parallel, chat in short Spanish, never touch `tools/verification/` (Kaegan's Garage).

## Project goal (director, 2026-11-26)
One of the goals is getting rid of the old stuff: remove obsolete code, docs, branches and unused files instead of piling up. On every ticket, propose what old item can be deleted (ticket + director OK first).

## Evidence rule (director, 2026-11-26)
Evidence is end to end and 'no evidence' is FORBIDDEN as an answer. If a step of a task has no proof, find out why and make the program record it (event / audit / file). Never show or accept a box without real proof.

## DEV vs test/main (director, 2026-11-26)
In DEV the agent and the engine run unblocked: OpenShift (oc_tunnel) apps behave exactly like the Docker lab (modes, methods, custom paths, auto-accept, Garage). Safety limits and their questions (read-only, passive-only, approvals, security review) belong to the test and main branches only.

## MVP in DEV (the current focus)
1. T-113 (now task T-200): release build of Garage 2.0 + engine restart. Gate "tests green" dropped (director, 2026-11-25).
2. T-093: active scan in the lab (the director re-accepts the layer + Authorize all).
3. Live proofs: T-097 (Authorize all, one row per mode), T-099 (scan > 700 s), T-100 (button decides an approval).
4. Later, with the director's OK: the 57 UNKNOWN files (T-111) + push dev to GitHub by a Copilot committer agent.

## Where scanner-dev tasks live (director, 2026-11-26: replaces the 2025-11-25 rule)
- NO .md files from Claude: no task files, no plan files, nowhere (director, 2026-11-26: "tu no creas .md para los planes").
- The TICKET is the task. Claude assigns the agent to the ticket, writes the scope as a ticket comment, and the agent reads the ticket and answers in it.
- Assignee = the launcher's default agent name `copilot-<External>` (for example `copilot-T-203`), because with no task file the launcher uses that default.
- Launcher: the ORCHESTRATOR launcher, only executed, never edited (director answer 3B). Open point: it reads tasks only from the orchestrator tasks/ folder. Scripts of this repo: `bin/projects/` (csbc_run_allowed.sh, csbc_scanner_up.sh, csbc_tests.sh, from T-125).
- Board: one shared Board until the split (F2/P3, ORCHESTRATOR session). Touch only scanner tickets.

## Scanner tickets
csbc-cnh.2..7, csbc-30d, csbc-dz5, csbc-cnh.8.3 (T-096), app bugs (cnh.5.12, 5.15, 5.16, 6.9, 7.8), csbc-cnh.9.1 (tests, parked).

## Other director's interest (2026-11-26, demo meeting)
Another director (not ours) asked for help: their interest is the scanner and the recommendations. Not a focus change: remediation (FIX/PR, csbc-k33.1) stays.

## Diagrams (director 2026-11-26)
Every diagram (per task, architecture, admin page, Control Center, deck) is made by Archify (~/.agents/skills/archify, finalize + browser-check), through Copilot agents or the engine's Archify path (tools/archify_task.mjs). Never hand-drawn SVG, never drawn by Claude. All diagrams share one source and one vocabulary.

## Parked (do not continue without the director)
Test reduction (csbc-cnh.9.1). Done, not committed, no independent proof:
- test/: 53 -> 12 tests, verify-pr.yml only "unit" (T-131 scanner, out of credits, no report).
- evaluation/: 14 files done; browser, cli, contract and test_control_center.mjs are left (T-130, out of credits).
- Not moved yet to the test branch: evaluation/test_verification_executor.py, test/verification-pilot/.
- Bug cnh.6.9 (2 failing asserts in test_admin_authorize) disappears with the test reduction.
