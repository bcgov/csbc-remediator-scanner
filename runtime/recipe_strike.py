"""DEV only: a Garage 2.0 recipe refusal is a strike, not a block. The refused intent is closed as
'refused' with its reason (the agent reads it in the graph), the agent may retry once; after the
second refusal the candidate is recorded 'unverified (refused: <reason>)' and the agent moves on."""

from .contracts import decode_json, encode_json, safe_error
from .signal_coverage import _tokens

RETRIES = 1


def candidate(payload):
    recipe = (payload or {}).get("recipe") or {}
    claim = (recipe.get("hypothesis") or {}).get("claim") if isinstance(recipe.get("hypothesis"), dict) else None
    return str(claim or recipe.get("recipe_ref") or ((payload or {}).get("tags") or {}).get("vulnclass") or "candidate")[:80]


def refuse(store, lab_auto, task_id, pending, error):
    """Close the pending verify intent as refused and record the strike (and 'unverified' on the last one).
    Outside DEV (no standing accept) the refusal is re-raised: today's behavior."""
    if not (error.code == "invalid_agent_decision" and pending["tool"] == "verify_candidate"
            and lab_auto is not None and lab_auto.standing):
        raise error
    reason = safe_error(error)
    payload = decode_json(pending["payload"])
    name = candidate(payload)
    with store.transaction():
        store.db.execute("UPDATE nodes SET state='refused',payload=? WHERE id=?",
                         (encode_json(dict(payload, refusal=reason)), pending["id"]))
        store._event(task_id, "recipe_strike", f"Recipe for '{name}' refused: {reason}")
        refused = [decode_json(row[0]) for row in store.db.execute(
            "SELECT payload FROM nodes WHERE task_id=? AND kind='intent' AND state='refused'", (task_id,))]
        if sum(bool(_tokens(candidate(p)) & _tokens(name)) for p in refused) > RETRIES:
            store._event(task_id, "unverified_candidate", f"{name}: unverified (refused: {reason})")
    store.next_tick(task_id)

