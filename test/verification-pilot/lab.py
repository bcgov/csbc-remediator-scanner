"""Disposable synthetic target. Nothing here is a real security finding."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/control":
            status, body = 200, b"lab-service-ready"
        elif self.path == "/probe":
            status = 200
            body = b"lab-vulnerable" if os.environ.get("LAB_MODE") == "baseline" else b"lab-fixed"
        else:
            status, body = 404, b"not-found"
        self.send_response(status)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args):
        pass


ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
