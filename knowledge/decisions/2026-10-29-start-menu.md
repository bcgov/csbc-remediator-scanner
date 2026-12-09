---
type: decision
tags: [onboarding, terminal]
updated: 2026-10-29
source: user confirmation
---
# Start menu before asking for app, finding, or owner
The agent greets the user and offers a menu first: discover vulnerabilities in a repo, review
existing findings (triage), continue a fix in progress, or explain how it works.

It asks for the app, finding ID, and merge owner only when the chosen path needs them
(single-finding work from stage 02 onward).

The agent works out the app, repo URL, and owner itself before it asks, choosing its own read-only
evidence. Local Docker only is a fixed rule, not a question. Stage 00 runs all hypotheses in one pass
and the owner reviews the full brief at the end. Stage steps state goals and required outputs; the
agent decides how to reach them within `governance/rules.md`.

Related: [[../../AGENTS.md]]
