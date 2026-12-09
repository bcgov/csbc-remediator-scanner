"""HTTP core shared by every route group: auth, host check, JSON replies, capped body reads."""

import hmac
import json
import logging

LOG = logging.getLogger("csbc.runtime.ui")
MAX_BODY_BYTES = 64 * 1024  # a launch, decision or control request is tiny; refuse anything bigger


class HttpCore:
    def log_message(self, fmt, *args):  # never the default: keeps request logging off stdout
        LOG.info("%s - %s", self.address_string(), fmt % args)

    def _authorized(self):
        header = self.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return False
        return hmac.compare_digest(header[len("Bearer "):], self.server.token)

    def _send_json(self, code, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _reject(self, code, message):
        self._send_json(code, {"error": message})

    def _path(self):
        return self.path.split("?", 1)[0]

    def _host_ok(self):
        # DNS-rebinding defence: only the literal loopback names on this server's port.
        port = self.server.server_port
        if self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}"):
            return True
        self._reject(403, "Host header does not match this server.")
        return False

    def _frame_headers(self):
        """Refuse to be framed by another origin (clickjacking the approval buttons)."""
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "frame-ancestors 'none'")

    def _read_body(self):
        """The request body, capped: this local tool only ever receives a few hundred bytes. Returns
        the bytes, or None after answering 400 (bad length) or 413 (too large)."""
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if length < 0:
            self._reject(400, "Invalid Content-Length.")
        elif length > MAX_BODY_BYTES:
            self._reject(413, "Request body is too large.")
        else:
            return self.rfile.read(length)
        return None
