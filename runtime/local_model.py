"""One planning call to a LOCAL OpenAI-compatible model (llama.cpp, Ollama, LM Studio, vLLM).

Configuration comes from the environment: CSBC_LLM_URL (for example http://127.0.0.1:8080/v1),
CSBC_LLM_MODEL, and an optional CSBC_LLM_KEY that is sent as a Bearer token and never logged.
Only a loopback host is accepted, over plain http, with no proxy and no redirect. The check is on
the URL text: a loopback port that forwards to another machine (a tunnel) is the operator's
responsibility. A remote provider is not supported here.

The bounds are those of model_worker: a hard time limit, a bounded output, no tools, no retry and
no fallback. The reply is data (one JSON decision for the Engine to validate), never a verdict."""

import http.client
import json
import os
import time
from urllib.parse import urlsplit

from . import agent_models, local_fit
from .contracts import RuntimeFault
from .model_worker import CALL_SECONDS, OUTPUT_BYTES

LOOPBACK = ("127.0.0.1", "localhost", "::1")


def _fail(message, code="local_model_failed"):
    return RuntimeFault(f"Local model planning failed: {message}. No fallback was used.", code)


def ask_http(prompt):
    """POST once to {CSBC_LLM_URL}/chat/completions and return the reply text, or raise RuntimeFault."""
    base = (os.environ.get("CSBC_LLM_URL") or agent_models.MODELS_URL.rsplit("/", 1)[0]).strip().rstrip("/")
    model = agent_models.selected("local") or os.environ.get("CSBC_LLM_MODEL", "")
    try:
        parts = urlsplit(base)
        host, port = parts.hostname, parts.port or 80
    except ValueError as error:
        raise _fail("CSBC_LLM_URL is not a valid URL", "local_model_unavailable") from error
    if parts.scheme != "http" or host not in LOOPBACK or not model:
        raise _fail("set CSBC_LLM_MODEL and set CSBC_LLM_URL to an http loopback address (127.0.0.1, localhost or ::1)",
                    "local_model_unavailable")
    headers = {"Content-Type": "application/json"}
    if os.environ.get("CSBC_LLM_KEY"):
        headers["Authorization"] = "Bearer " + os.environ["CSBC_LLM_KEY"]
    window = local_fit.context_length(host, port, parts.path, model, headers)
    prompt = local_fit.fit(prompt, window)  # context_too_large here: nothing is sent
    body = json.dumps({"model": model, "messages": [{"role": "user", "content": prompt}], "stream": False,
                       "max_tokens": local_fit.max_tokens()})
    deadline, chunks, size = time.monotonic() + CALL_SECONDS, [], 0
    connection = http.client.HTTPConnection(host, port, timeout=CALL_SECONDS)
    try:
        connection.request("POST", parts.path + "/chat/completions", body.encode(), headers)
        sock = connection.sock  # the connection drops its socket once a short reply is fully read
        response = connection.getresponse()
        if response.status != 200:
            hint = f" (prompt about {local_fit.tokens(prompt)} tokens; context {window})" if response.status == 400 else ""
            raise _fail(f"the server answered HTTP {response.status}{hint}")
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                raise _fail("the call exceeded its time limit", "local_model_timeout")
            if not response.isclosed():
                sock.settimeout(left)
            data = response.read(8192)
            if not data:
                break
            size += len(data)
            if size > OUTPUT_BYTES:
                raise _fail("the output exceeded its size limit", "local_model_output_too_large")
            chunks.append(data)
    except TimeoutError as error:
        raise _fail("the call exceeded its time limit", "local_model_timeout") from error
    except (OSError, http.client.HTTPException) as error:
        raise _fail("the server could not be reached", "local_model_unavailable") from error
    finally:
        connection.close()
    try:
        text = json.loads(b"".join(chunks).decode("utf-8"))["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError) as error:
        raise _fail("the reply is not a chat completion", "invalid_agent_decision") from error
    if not isinstance(text, str):
        raise _fail("the reply has no text", "invalid_agent_decision")
    return text
