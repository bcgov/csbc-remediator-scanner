# Assessment architecture — story and cases

Source: `governance/rules.md`, `pipeline/00_discover/CONTEXT.md`, and the approved
assessment contract. Cases describe intended behavior, not measured runs.

## The story

1. **Select a mode.** The operator chooses **Running application (default)** or explicitly selects **Source-only assessment**. These modes do not imply each other's permissions.
2. **Scope.** Before a run, the exact target, owner, data, routes, methods, and limits must be explicit. The owner approves this scope; missing or ambiguous facts stop the run.
3. **Start.** The operator runs `python agentic.py`. The launcher loads `identity/AGENTS.md` (identity, menu, control rules).
4. **Provider.** The launcher lists only the providers this machine can run. You pick one:
   - Hosted: Copilot CLI runs in the repository and calls the Copilot hosted models.
   - Local (optional): the launcher calls the `baseUrl` in `.agentic.local.json`. It works with any OpenAI-compatible server, not one fixed model.
5. **Workflow.** `pipeline/00–07` documents stage order and handoffs. The launcher only starts the provider; it does not select or advance stages. The agent follows verified development handoffs.
6. **Gate.** Before each capability call, the agent checks the current stage, approved target and scope, owner, and applicable governance rules. Readiness and owner acceptance are separate. Verified handoffs can continue with acceptance pending. A person must merge before stage 06. The owner must accept stage 06 before stage 07.
7. **Capability.** Initial running-mode permission covers only bounded connectivity and non-invasive reconnaissance. Every active vulnerability test needs specific additional approval. Deployment, infrastructure changes, and credential creation require separate authorization.
8. **Target and source.** Running mode contacts only the approved, already-running application. Source-only mode reads the explicitly selected repository and revision and makes no application endpoint requests.
9. **Memory.** The pipeline writes in three places:
   - `knowledge/`: durable app facts, findings, decisions.
   - Stage outputs: evidence and handoffs at each contract's required paths.
   - `ops/`: run log and stage metrics.
10. **Handoff.** A named person accepts stage outputs and reviews any proposed change. The agent never merges. Local provider mode remains chat and has no tool dispatcher.

## Cases

### A. Provider
| # | Case | Result |
|---|------|--------|
| A1 | Copilot CLI installed | Listed in the menu. Copilot CLI to Copilot hosted models |
| A2 | `.agentic.local.json` exists | Listed in the menu. Launcher calls `baseUrl` directly |
| A3 | Neither provider available | Launcher prints how to add one and stops |
| A4 | Only one provider available | Menu lists only that one |
| A5 | Local model reachable only through a tunnel or bridge | User sets up the tunnel first (for example an SSH tunnel) and sets `baseUrl` to it. The launcher does not start it |
| A6 | Local model unreachable | Launcher prints the error and keeps the chat open |

### B. Assessment mode
| # | Case | Result |
|---|------|--------|
| B1 | Running application (default) | Assess only the exact, already-running target and approved routes/methods. Initial permission is bounded connectivity and non-invasive reconnaissance |
| B2 | Source-only assessment (explicit selection) | Read only the selected source and revision. Do not request application endpoints |
| B3 | Mode not explicitly selected when source-only is intended | Stop and ask; running application remains the default |
| B4 | Target discovered or inferred by the agent | Not allowed. The user must name the exact target for this run |
| B5 | Deployment, infrastructure change, or credential creation | Outside initial permission; require separate authorization |

### C. Preflight (governance)
| # | Case | Result |
|---|------|--------|
| C1 | All facts present (stage, app, target, scope, owner) | Capability call proceeds |
| C2 | Scope missing | Stop before the call. No tunnel, no token |
| C3 | No named owner in `knowledge/apps/<app>/index.md` | Do not start a finding stage |
| C4 | Target not named for this run | Stop. A prior approval does not cover a new target, scope, or run |
| C5 | Previous output is verified; human acceptance is pending | Record readiness and pending acceptance separately. Continue unless another gate is unmet |
| C6 | Stage skipped | Not allowed. Follow `00_discover` to `07_report` |
| C7 | Existing finding with inputs present | May start at `01_triage` |
| C8 | New third-party dependency | Needs an owner-accepted entry in `knowledge/decisions/` |
| C9 | A required input, fact or action permission is missing | Stop and ask. Pending acceptance never grants permission |
| C10 | Stage 05 patch is ready but no person merged it | Pause before stage 06. The agent never merges |
| C11 | Stage 06 is complete but owner acceptance is pending | Do not start stage 07 |

### D. Running-application connectivity and active tests
| # | Case | Result |
|---|------|--------|
| D1 | Exact target, owner, data, routes, methods, and limits approved | Bounded connectivity and non-invasive reconnaissance may begin |
| D2 | Any required scope fact is missing or ambiguous | Stop before contacting the target |
| D3 | Active vulnerability test is proposed | Obtain specific approval for that test and target scope before running it |
| D4 | Active-test approval is absent | Do not run the test; remain within the initial non-invasive permission |
| D5 | Deployment or infrastructure change is proposed | Stop until separately authorized |
| D6 | Credential creation or token acquisition is proposed | Stop until separately authorized |
| D7 | Approved target does not respond | Stop and report; do not retry against a different target |
| D8 | Source-only mode is selected | No application endpoint requests, tunnels, or target credentials |

### E. Pipeline and results
| # | Case | Result |
|---|------|--------|
| E1 | Fix covers the full finding text | `fixed` |
| E2 | Spec narrower than the finding | Dropped part is `accepted-gap`. Finding counts as `partial` |
| E3 | Change touches no path named in the finding | Not a fix. Refuse |
| E4 | Only an evidence or docs file changed | Never counts as a fix |
| E5 | Recheck fails | `not-fixed` |
| E6 | A known check fails | Goes in `known-residuals.md`. It must not hide a new failure |
| E7 | Slice 1 not merged by a person | Do not start slice 2 |

### F. Handoff and learning
| # | Case | Result |
|---|------|--------|
| F1 | Work is ready | Keep it local. External publication and the exact PR need explicit permission |
| F2 | Anyone asks the agent to merge | Not allowed. A named person merges |
| F3 | A problem repeats | Do not edit `governance/` or a stage `CONTEXT.md`. Follow `governance/learning-policy.md` |

## Evidence boundary

These are contract diagrams and cases, not evidence that a scanner run or
active vulnerability test occurred. Preflight labels describe instructions to
the agent. They do not prove software enforcement. The current gallery includes
working-tree provenance; its base revision does not validate dirty contract files.
