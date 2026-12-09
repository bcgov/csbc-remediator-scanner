# Learning policy

How this agent's own instructions change. This is the only path. No other
file in `governance/`, no `pipeline/*/CONTEXT.md`, is edited to fix a
repeated problem outside this loop.

## The loop
**Observe → Suggest → Review → Approve → Publish**

1. **Observe** — the agent notices a repeated problem: the user corrected
   the same kind of mistake more than once.
2. **Suggest** — the agent adds one row to `governance/change-log.md` with
   state `suggested`: what file should change, what the current text says,
   what it proposes instead, and why (which repeated problem it fixes). The
   agent does not edit the live file.
3. **Review** — a human reads the suggestion against the actual repeated
   problem, not just the proposed wording.
4. **Approve** — the human sets the row to `approved` or `rejected` in
   `governance/change-log.md`. A rejected row stays in the log; it is not
   deleted.
5. **Publish** — only after `approved`, a human edits the live file
   (`governance/rules.md`, a stage `CONTEXT.md`, etc.) and sets the row to
   `published`.

## Where the agent stops
The agent stops at step 2 (**Suggest**). Steps 3 to 5 are human-only. This
matches "Never merge" in `governance/rules.md`: the agent proposes, a named
person decides and publishes.

## Director-authorized exception
The director may authorize an agent to publish one specific change. The
authorization names the exact files and the date. The agent still adds a
row to `governance/change-log.md`. The row states who authorized the
change, when, and the exact files. The row state stays `suggested` until
the director sets it. The agent never extends the exception to other
files, and never approves its own row. A change published under this
exception is not a precedent.

## Why
A change made once in `output/` fixes one run. A change made here, after
review, fixes every future run. Skipping Review and Approve would let a
single bad correction become a permanent, unreviewed rule.
