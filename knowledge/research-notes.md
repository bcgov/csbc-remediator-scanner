Research from 13–14 October 2026. Tool-agnostic template (Claude Code, GitHub Copilot, Codex/ChatGPT, Cursor, Gemini CLI, local models).
**Legend**
- ✅ Verified in a primary or independent source
- ⚠️ Claimed by the author or the vendor, with no independent verification
- ❓ Not verified / own inference
---
## 1. Summary
- **Decision:** use **one agent** that works through a **folder structure** (ICM method). Do not use a multi-agent system or a framework.
- **Why:** it costs fewer tokens, you can audit it in git, it does not depend on a framework that becomes obsolete, and it works with any tool that reads files.
- **Memory:** a `knowledge/` folder in OKF style (markdown + YAML, versioned in git).
- **Continuous improvement:** if a problem repeats, fix the source (the instructions). Do not fix only the output.
- **Multi-agent** is for large tasks that can run in parallel, when there is evidence that it is needed.
---
## 2. Findings
### 2.1 One agent vs. multi-agent
- ✅ Anthropic: many teams spent months on multi-agent architectures. Then they found that a better prompt for one agent gave equal results. Multi-agent systems use **3 to 10 times more tokens**. Multi-agent works better in three cases: polluted context, tasks that can run in parallel, or specialization that improves tool selection.
- ✅ Cognition (Devin) published "Don't Build Multi-Agents": multi-agent systems are fragile and hard to debug. Agents with partial context make decisions that conflict. Months later, they softened this view: they built some specific multi-agent flows.
### 2.2 Ruflo (formerly Claude Flow)
- ✅ Open source (MIT) orchestration layer **on top of** Claude Code/Codex: swarms with a "queen" agent, more than 60 agents, its own memory, more than 300 MCP tools.
- ⚠️ The savings figures (50–75% of tokens) come from the project or from guides that promote it. There are no independent benchmarks.
- **Conclusion:** it is not suitable as a base. It adds complexity. At most, use it in a limited experiment.
### 2.3 ICM — Interpretable Context Methodology (Jake Van Clief)
- ✅ Paper on arXiv (2603.16021, v2 of 18 Mar 2026), with co-author David McDermott, affiliation "Eduba, University of Edinburgh". It is a **preprint, with no peer review**.
- ✅ Core idea: numbered folders are stages. Markdown files are instructions and context. One agent reads the right files at the right time. Local scripts do the work that does not need AI.
- ✅ **5 context layers:**
| Layer | File | Question it answers | Approx. tokens ⚠️ |
|---|---|---|---|
| 0 | Identity file (CLAUDE.md in the paper) | Where am I? | ~800 |
| 1 | Root CONTEXT.md | Where do I go? | ~300 |
| 2 | CONTEXT.md of each stage | What do I do? (Inputs / Process / Outputs) | 200–500 |
| 3 | references/, governance/ | Which rules apply? (stable between runs) | 500–2,000 |
| 4 | output/ | What do I work with? (changes in each run) | varies |
- ⚠️ According to the paper, each stage loads 2,000–8,000 tokens, against more than 40,000 if everything loads at once. These are the author's examples, not a controlled measurement.
- ✅ **Limits that the paper itself states:** informal data from a community of 52 members, by invitation only (selection bias and enthusiasm bias); no controlled comparison against loading all the context; tested only with Claude Opus/Sonnet 4.6.
- ✅ **Where it does not work, according to the paper:** real-time multi-agent collaboration, systems with many concurrent users, and complex automatic branching.
- ✅ **"Edit the source" principle:** to fix the output is like to patch the binary (it fixes this run). To fix the instruction or the reference fixes all future runs. If you make the same correction many times, change the source.
- ✅ **Who Jake is:** former US Marine (enlisted in 2015), graduate of Flagler College in political science. He has a community on Skool (Clief Notes) with a free tier and a VIP tier at $97/month. ❓ I did not confirm his exact position at Edinburgh.
- ❓ There is almost no independent opinion. What exists comes from his community or from people who adopted it. I found no criticism on Reddit or Hacker News.
### 2.4 OKF — Open Knowledge Format (memory)
- ✅ Specification from Google Cloud (v0.1, June 2026; some implementations already use v0.2): a folder of markdown files with a YAML header, linked to each other, with one `index.md` per folder.
- ✅ Pros: portable, readable by humans and agents, versioned in git, and the links form a graph.
- ⚠️ Cons: it is very new. It is not clear that this format will survive (but markdown + git is a safe bet). Memory can collect junk if nobody maintains it.
- **ICM and OKF are complementary:** ICM = workflow, OKF = memory. The workflow reads from memory and writes back to it.
### 2.5 Context engineering according to Anthropic (Sept. 2025)
- ✅ Context is a finite resource. More tokens can mean worse performance.
- ✅ Techniques for long tasks: **compaction** (summarize and restart), **structured notes** outside the context (like NOTES.md), and **sub-agents** with clean context.
- ✅ Warning: summaries that are too aggressive can lose important details. First, make sure you lose nothing. Then tune.
### 2.6 When the context loads (Claude Code as reference)
- ✅ At start: the root instruction file, plus the name and description of each skill (~100 tokens per skill, according to the official documentation).
- ⚠️ There are reports on GitHub that more than this loads in practice (one user measured 4–5 thousand tokens with 81 skills).
- ✅ On demand: the skill body when the skill is used, extra files when the task reaches them, and the files in folders only when the agent opens them.
- ✅ After compaction, the root file is read again.
- ❓ The other tools have similar mechanisms, but I did not verify them in detail.
### 2.7 Input files by tool
| Tool | Files it reads |
|---|---|
| Claude Code ✅ | CLAUDE.md (supports `@imports`) |
| GitHub Copilot ✅ | AGENTS.md, .github/copilot-instructions.md, .github/instructions/*.instructions.md (Copilot CLI also reads CLAUDE.md and GEMINI.md) |
| Codex / ChatGPT ✅ | AGENTS.md (hierarchical: the nearest file wins) |
| Cursor ✅ | AGENTS.md, CLAUDE.md, .cursor/rules/*.mdc |
| Gemini CLI ✅ | GEMINI.md, AGENTS.md |
| Aider / OpenCode / Goose ✅ | AGENTS.md or its own file |
| Local model (Ollama) ❓ | Depends on the agent that uses it. The Open WebUI chat alone does not browse folders. |
- ✅ **Risk:** rules that contradict each other between AGENTS.md and CLAUDE.md confuse the agent.
- ✅ **Mitigation:** AGENTS.md is the single source. The other files are one-line adapters. Tools such as `whichrules` detect conflicts (and can fail the CI).
### 2.8 Complements evaluated
| Tool | What it does | Status | Recommended use |
|---|---|---|---|
| **ASD-STE100** (Simplified Technical English) | Aerospace standard: short sentences, active voice, one action per sentence | ✅ real standard; ⚠️ improvements reported by skill authors | Write the folder instructions |
| **Ponytail** | Skill that stops the agent from over-building (decision ladder) | ✅ 162k stars, v5 of 7 Oct 2026; ⚠️ author's benchmarks | Optional for code tasks |
| **Caveman** | Makes responses shorter; caveman-compress compresses memory files (~45%) | ⚠️ author's figures; adds 1–1.5k tokens per turn; prose is ~6% of a typical session | Compress large reference files |
| **Jev** (TypeSafe AI) | Typed decision model, does not generate text; $0.042/M input, output free | ✅ independent evaluations: good at simple decisions, weak at multi-step; cloud only | Cheap routing and classification. ❓ Check the data policy before use |
| **n8n** | Visual automation | ✅ useful for defined flows and integrations | Triggers and integrations, not the agent logic |
| **JEPA** (LeCun) | Research architecture (vision/video/robotics) | ✅ no usable model for code or chat | Not applicable today |
### 2.9 Metrics
- ✅ Time: the agent can record exact time with `date -Iseconds` at the start and end of each stage.
- ✅ Tokens: **the agent cannot count its own tokens reliably**. Get them from the tool. Claude Code saves sessions in JSONL in `~/.claude/projects/` and supports OpenTelemetry.
- ❓ Copilot, Codex, Cursor and local models: I did not verify where they show token usage.
---
## 3. Template
### 3.1 Structure
```
project/
├── AGENTS.md                 # Layer 0: single source of instructions
├── adapters/                 # Copy only the ones each tool uses
│   ├── CLAUDE.md             #   → repo root
│   ├── copilot-instructions.md  # → .github/
│   └── GEMINI.md             #   → repo root
├── CONTEXT.md                # Layer 1: routing of tasks to stages
├── governance/                  # Layer 3: stable between runs
│   ├── rules.md              #   global rules (STE, minimalism, security)
│   └── prompts/
│       ├── CONTEXT.md        #   index of the prompt library
│       ├── review.md
│       └── summarize.md
├── knowledge/                   # OKF-style memory
│   ├── index.md
│   └── decisions/
│       └── example-decision.md
├── pipeline/
│   ├── 01_discover/
│   │   ├── CONTEXT.md        # Layer 2: stage contract
│   │   ├── references/       # Layer 3: only for this stage
│   │   └── output/           # Layer 4: result + summary.md
│   ├── 02_build/
│   │   └── ...
│   └── 03_review/
│       └── ...
└── run-log.md                # Times and tokens per run
```
### 3.2 `AGENTS.md`
```markdown
# Project agent instructions
## Where you are
This is a folder-based workflow. One agent runs all stages in order.
## How to start
1. Read CONTEXT.md. Find the stage for the task.
2. Read only that stage's CONTEXT.md and the files in its Inputs table.
3. Do not read other stage folders.
## Rules
Read governance/rules.md before the first stage. Follow it in every stage.
## Before you build
Ask the user up to 3 questions until the goal, the input, and the output are clear.
Do not start until the user answers.
## Memory
- Read knowledge/index.md at the start of a run.
- Read a memory file only when the current stage needs it.
- When the user confirms a decision, write it to knowledge/ in the format of knowledge/decisions/example-decision.md.
- Do not write guesses to memory.
## Context
- Each stage writes output/summary.md (max 15 lines). The next stage reads the summary first, and the full output only if it needs more.
- If the tool supports context compaction, compact between stages. Never compact in the middle of a stage.
## Metrics
- At stage start and stage end, run `date -Iseconds`. Write both times and the duration to run-log.md.
- At the end of the run, get token counts from the tool's own usage data. Do not estimate tokens. If no data exists, write "tokens: not available".
## Fix the source, not the output
If the user corrects the same kind of problem more than once, propose a change to the stage CONTEXT.md or to governance/. Do not only fix the output.
## End of each run
Report in 4 lines: what you did, what you skipped, what you did not verify, total time and tokens.
```
### 3.3 Adapters (one line each)
`adapters/CLAUDE.md` → copy to the root:
```markdown
@AGENTS.md
```
`adapters/copilot-instructions.md` → copy to `.github/`:
```markdown
Follow the instructions in AGENTS.md at the repository root.
```
`adapters/GEMINI.md` → copy to the root:
```markdown
Follow the instructions in AGENTS.md at the repository root.
```
> Codex and Cursor read AGENTS.md directly. For Copilot and Gemini, the sources say they also read AGENTS.md. The adapter is only for safety. Do not put your own rules in the adapters.
### 3.4 `CONTEXT.md` (layer 1, routing)
```markdown
# Routing
| If the task is... | Go to stage |
|---|---|
| Understand a new request or codebase | pipeline/01_discover |
| Write or change code or documents | pipeline/02_build |
| Check work against done criteria | pipeline/03_review |
Shared resources: governance/rules.md, governance/prompts/CONTEXT.md, knowledge/index.md
```
### 3.5 `governance/rules.md`
```markdown
# Global rules
## Writing
Write all instructions and reports in ASD-STE100 style: short sentences, active voice, one action per sentence.
## Minimal work
Before you write code or files:
1. Does this need to exist? If no, skip it.
2. Does the project already have it? Use it.
3. Does the standard library or platform do it? Use it.
4. Only then, write the minimum that works.
## Never cut
Validation, error handling, security, accessibility.
```
### 3.6 `governance/prompts/CONTEXT.md` (library index)
```markdown
# Prompt library
| File | Use when |
|---|---|
| review.md | Checking output against done criteria |
| summarize.md | Writing output/summary.md at the end of a stage |
Load a prompt only when a stage's Inputs table lists it.
```
### 3.7 `pipeline/01_discover/CONTEXT.md` (layer 2, contract)
```markdown
# Stage 01: Discover
## Inputs
| Layer | File | Why |
|---|---|---|
| 3 | ../../governance/rules.md | Global rules |
| 3 | references/ | Stage-specific references |
| 4 | User request | The task |
## Process
1. Ask the user up to 3 questions (see identity/AGENTS.md).
2. Write the goal, input, output, and done criteria.
## Outputs
- output/brief.md
- output/summary.md (max 15 lines)
## Verify
- The brief has a goal, an input, an output, and done criteria.
- The user confirmed the brief.
```
### 3.8 `pipeline/03_review/CONTEXT.md`
```markdown
# Stage 03: Review
## Inputs
| Layer | File | Why |
|---|---|---|
| 3 | ../../governance/prompts/review.md | Review method |
| 4 | ../01_discover/output/brief.md | Done criteria |
| 4 | ../02_build/output/summary.md | What was built |
## Process
1. Compare each output with the done criteria.
2. Check for bugs, missing validation, and security problems.
3. List each problem: what it is, where it is, how to fix it.
Do not fix problems here. Report them.
## Outputs
- output/review.md
- output/summary.md
## Verify
- Each done criterion has a pass or fail.
```
### 3.9 `knowledge/` (OKF style)
`knowledge/index.md`:
```markdown
# Memory index
| File | Type | Summary |
|---|---|---|
| decisions/example-decision.md | decision | Example format |
```
`knowledge/decisions/example-decision.md`:
```markdown
---
type: decision
tags: [example]
updated: 2026-10-14
source: user confirmation
---
# Example decision
One agent with folders, not multi-agent.
Related: [[../index.md]]
```
### 3.10 `run-log.md`
```markdown
# Run log
## Run YYYY-MM-DD
| Stage | Start | End | Duration | Tokens |
|---|---|---|---|---|
| 01_discover | | | | |
| 02_build | | | | |
| 03_review | | | | |
| Total | | | | |
```
### 3.11 How to use it by tool
| Tool | What to do |
|---|---|
| Claude Code | Copy `adapters/CLAUDE.md` to the root |
| GitHub Copilot | Copy `adapters/copilot-instructions.md` to `.github/` |
| Codex / ChatGPT | Nothing extra: it reads AGENTS.md |
| Cursor | Nothing extra: it reads AGENTS.md |
| Gemini CLI | Copy `adapters/GEMINI.md` to the root |
| Local model | Use an agent that reads files (Aider, OpenCode, Goose) ❓ Ollama compatibility not verified |
---
## 4. Why each part
| Part | Reason | Source |
|---|---|---|
| One agent | Multi-agent uses 3–10x more tokens. One well-guided agent is usually enough | Anthropic; Cognition |
| Numbered folders | The run order is visible in the structure. To change the order, rename folders | ICM paper |
| AGENTS.md as single source | Most tools share this file. It prevents contradicting rules | whichrules; per-tool standards |
| One-line adapters | Tools that do not read AGENTS.md point to it. No rules are duplicated | Claude Code docs (@imports) |
| CONTEXT.md per stage with an Inputs table | It makes what each stage loads explicit, editable and auditable | ICM paper, layer 2 |
| Layer 3 separate from layer 4 | Stable rules vs. material from each run. The model treats them differently | ICM paper |
| Load only the current stage | Less irrelevant context = better performance | Anthropic; ICM paper ("lost in the middle") |
| `summary.md` between stages | Structured notes outside the context. It makes compaction easier | Anthropic (context engineering) |
| 15-line limit on the summary | Balance between savings and not losing details; ❓ adjustable, not measured | Anthropic's warning about aggressive summaries |
| Verify section | The AI checks against a defined criterion before delivery | ICM paper (future proposal) |
| Questions before starting | It prevents work based on wrong assumptions | ICM (questionnaire); Grill Me |
| Prompt library with index | Reuse without loading everything. Each stage references only what it uses | ICM paper (routing inside layer 3) |
| `knowledge/` in OKF style | Portable, readable, versioned memory | OKF specification |
| STE rules | Less ambiguity in the instructions | ASD-STE100 |
| Minimalist ladder | It prevents over-building | Ponytail |
| Metrics with `date` and the tool | The agent cannot count its tokens. It can measure time exactly | OpenTelemetry docs in Claude Code |
| Fix the source | A fix in the instruction is valid for all future runs | ICM paper, section 6.3 |
---
## 5. Risks and what is not verified
- ICM was tested only with Claude models. With other models, mainly small local ones, you must measure. ❓
- There is no controlled comparison that shows that ICM improves quality. ⚠️
- The evidence about ICM comes almost all from its author and his community. ⚠️
- OKF is very new and can change. ⚠️
- The savings figures of Ruflo, Caveman and Ponytail are measured by their own authors. ⚠️
- Where to see token usage outside Claude Code. ❓
- The data policy of Jev for government use. ❓
- With multi-stage and no human between stages, errors accumulate. The paper is designed with human review at each stage. ✅
---
## 6. Sources
**One agent vs. multi-agent**
- Anthropic — Building multi-agent systems: https://www.claude.com/blog/building-multi-agent-systems-when-and-how-to-use-them
- Cognition — Don't Build Multi-Agents: https://cognition.ai/blog/dont-build-multi-agents
- Summary of the debate: https://patmcguinness.substack.com/p/the-ai-agent-architecture-debate
**ICM and Jake Van Clief**
- ICM paper (arXiv): https://arxiv.org/abs/2603.16021
- ICM Architect (GitHub): https://github.com/RinDig/icm-architect
- Flagler College on Jake: https://www.flagler.edu/news-events/news/uncovering-benefits-ai-education-flagler-grads-journey
- Review of Clief Notes: https://aifunnelinsider.com/clief-notes-review-2026/
- ICM vs OKF (community): https://www.skool.com/cliefnotes/icm-vs-okf?p=42282a25
**OKF**
- Summary of the specification: https://agentic-ai.readthedocs.io/en/latest/Standards/open-knowledge-format/
- OKF explained: https://alexop.dev/posts/open-knowledge-format-markdown-frontmatter-agent-knowledge/
## What we learned making evidence end to end (2026-11-26)
- `identity/AGENTS.md` was not read through the layer door (`FIXED_FILES`), and Copilot auto-loaded the root `AGENTS.md`. Fixed: door read and `--no-custom-instructions` (eda19d9, ed6dce8).
- The Rust gate decision and the container exit and time were not recorded. Fixed: `toolrun` event (7e89b47).
- A scan dispatch had no recorded reason. Fixed: optional `why` field (290e72e).
- The Garage claim was not stored. Fixed: `hypothesis` event with refutation result (290e72e).
