"""The referee: the one place that decides what the engine does when the Main Agent's proposal
cannot proceed -- a duplicate or out-of-plan dispatch, or a prompt that outgrew the planner. Instead
of a hard block that kills the task, it rules in graduated layers and always records the reason so
the agent and the report can see it. The ruling is deterministic today (a per-task strike score);
that score is the single hook to make it probabilistic (an LLM referee) later, without rewiring the
engine. It never changes task state itself; the caller carries out the ruling."""

REORIENT, STOP = "reorient", "stop"
MAX_STRIKES = 3  # after this many unusable proposals in one task, finish on the evidence gathered


def rule(store, task_id, why, recoverable=True):
    """Record `why` and decide the response. Returns (action, strikes).

    - recoverable (e.g. a duplicate or out-of-plan dispatch): REORIENT for the first strikes so the
      agent re-plans with the reason, then STOP once the strike score reaches MAX_STRIKES (no loop).
    - not recoverable (e.g. the prompt outgrew the planner): STOP at once; re-planning cannot help.

    The strike score is store.note_skip's running count. A probabilistic referee would replace the
    `>=` test below with a model score over the same recorded context, nothing else moves."""
    strikes = store.note_skip(task_id, why)
    stop = (not recoverable) or strikes >= MAX_STRIKES
    return (STOP if stop else REORIENT), strikes
