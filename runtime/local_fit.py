"""Fit the local planner prompt into the local model context window, or refuse before sending.

vLLM answers HTTP 400 when prompt tokens + max_tokens exceed its max-model-len. Tokens are estimated
as bytes / BYTES_PER_TOKEN: on the gemma-3 tokenizer real task prompts measured 2.4 to 2.9 bytes per
token, and 1.6 for a tail of hex ids, so 2.0 keeps a margin. Only a copy of the graph inside the
prompt's task data is shortened, step by step; if it still cannot fit, context_too_large is raised."""

import http.client, json, os

from .contracts import RuntimeFault, encode_json

BYTES_PER_TOKEN = 2.0
NUDGE_TOKENS = 400  # signal_finish may append a re-ask note after the task data
MARK = "\nTask data:\n"
NOTE = "Graph shortened to fit the local model context: edges, anchors and older details were removed."


def max_tokens():  # the reply budget sent to the model
    return int(os.environ.get("CSBC_LLM_MAX_TOKENS") or 1024)


def context_length(host, port, path, model, headers):
    """The model's context_length from GET {path}/models, else CSBC_LLM_CONTEXT, else 16384."""
    connection = http.client.HTTPConnection(host, port, timeout=10)
    try:
        connection.request("GET", path + "/models", headers=headers)
        rows = json.loads(connection.getresponse().read(1 << 20))["data"]
        return int(next(row["context_length"] for row in rows if row.get("id") == model))
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError, StopIteration):
        return int(os.environ.get("CSBC_LLM_CONTEXT") or 16384)
    finally:
        connection.close()


def tokens(text):
    return int(len(text.encode()) / BYTES_PER_TOKEN) + 1

def _cap(value, size, items):
    if isinstance(value, str):
        return value if len(value) <= size else value[:size] + "..."
    if isinstance(value, list):
        return [_cap(v, size, items) for v in value[:items]]
    if isinstance(value, dict):
        return {k: _cap(v, size, items) for k, v in value.items()}
    return value

def _signals(evidence):
    """Scan evidence keeps only its signals (name, cwe, uris); other evidence is dropped."""
    try:
        found = json.loads(evidence)["records"]["signals"]
        return [{"name": s.get("name"), "cwe": s.get("cwe"),
                 "uris": [i.get("uri") for i in s.get("instances") or []]} for s in found]
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def _slim(node):
    payload = dict(node.get("payload") or {})
    if isinstance(payload.get("evidence"), str):
        payload["evidence"] = _signals(payload["evidence"])
    if node["kind"] == "digest":
        payload = {}
    return dict(node, payload=payload)

def _steps(graph):
    """Smaller and smaller copies of the graph for the prompt."""
    drop = ("task_id", "last_heartbeat_at")
    nodes = [{k: v for k, v in n.items() if k not in drop} for n in graph["exploration"]["nodes"]]
    base = dict(graph, anchors=[], assets=dict(graph["assets"], edges=[]), exploration={"nodes": nodes, "edges": []})
    yield base
    nodes = [_slim(n) for n in nodes]
    yield dict(base, exploration={"nodes": nodes, "edges": []})
    for size, items in ((1200, 30), (600, 16), (300, 12), (120, 6), (60, 3)):
        yield dict(base, exploration={"nodes": _cap(nodes, size, items), "edges": []})
    nodes = _cap(nodes, 60, 3)
    while any(n["kind"] != "intent" for n in nodes[2:]):  # oldest non-intent nodes go first; begin + goal stay
        old = next(i for i, n in enumerate(nodes) if i >= 2 and n["kind"] != "intent")
        nodes = nodes[:old] + nodes[old + 1:]
        yield dict(base, exploration={"nodes": nodes, "edges": []})


def fit(prompt, window):
    """Return the prompt, shortened if needed, so prompt + reply fit the window; else raise."""
    budget = window - max_tokens() - NUDGE_TOKENS
    if tokens(prompt) <= budget:
        return prompt
    head, mark, rest = prompt.partition(MARK)
    try:
        data, end = json.JSONDecoder().raw_decode(rest)
        steps = _steps(data["graph"])
    except (ValueError, KeyError, TypeError):
        steps = ()
    for graph in steps:
        text = head + mark + encode_json(dict(data, graph=graph, graph_note=NOTE)) + rest[end:]
        if tokens(text) <= budget:
            return text
    raise RuntimeFault(
        f"The local planner prompt needs about {tokens(prompt)} tokens, but the local model context is {window} "
        f"tokens with {max_tokens()} kept for the reply, even after shortening the graph; nothing was sent. "
        "Raise the model max-model-len or use another planner.", "context_too_large")
