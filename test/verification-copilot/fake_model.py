"""Synthetic OpenAI-compatible fixture, not an actual model or provider."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import time


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 1_000_000:
                raise ValueError("size")
            raw = self.rfile.read(length)
            data = json.loads(raw)
            # The real pinned CLI must expose no tools to this synthetic model.
            if data.get("tools") or any(secret in raw for secret in (
                b"example/synthetic-lab", b"lab-approval", b"http://lab:8080", b"SECRET-SHOULD-NOT-LEAK",
            )):
                raise ValueError("unexpected tools or private facts")
        except (ValueError, TypeError, json.JSONDecodeError):
            self.send_response(400)
            self.end_headers()
            return
        text = "The supplied synthetic check has a recorded outcome. A human must review it before using it as proof."
        metadata = {"id": "chatcmpl-synthetic", "created": int(time.time()), "model": "synthetic-stub"}
        if data.get("stream"):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for choice in (
                {"index": 0, "delta": {"role": "assistant", "content": text}, "finish_reason": None},
                {"index": 0, "delta": {}, "finish_reason": "stop"},
            ):
                self.wfile.write(("data: " + json.dumps({**metadata, "object": "chat.completion.chunk", "choices": [choice]}) + "\n\n").encode())
            self.wfile.write(b"data: [DONE]\n\n")
        else:
            body = json.dumps({**metadata, "object": "chat.completion", "choices": [{"index": 0, "message": {"role": "assistant", "content": text}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20}}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    def log_message(self, *_args):
        pass


ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
