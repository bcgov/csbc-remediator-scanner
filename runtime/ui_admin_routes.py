"""The admin web: static files from apps/admin-web at /admin, and the Archify architecture
diagram (ops/architecture.html) at /admin/diagrams/. Like the dashboard page these carry no data and need no token; the data comes from
the token-protected /api/admin/* and /api/health routes. File names are matched against a fixed
pattern, so no path can leave its folder."""

import hmac
import re

from tools import layer_proxy

from . import report_store, task_diagram

ADMIN_DIR = layer_proxy.ROOT / "apps" / "admin-web"
DIAGRAM_DIR = layer_proxy.ROOT / "ops"
ADMIN_PREFIX, DIAGRAM_PREFIX, INDEX = "/admin", "/admin/diagrams/", "index.html"
STATIC_NAME = re.compile(r"[a-z0-9-]+\.(html|js|css)")
TASK_DIAGRAM = re.compile(r"/task-diagram/([0-9a-f]{32})\.([0-9a-f]{32})")
DIAGRAM_NAME = re.compile(r"(architecture|layer-(identity|workflow|knowledge|capabilities|governance|database))\.html")
CONTENT_TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
                 ".css": "text/css; charset=utf-8"}
PAGE_CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-src 'self'; "
            "img-src 'self' data:; frame-ancestors 'none'")
# Archify's generated viewers carry their own inline script and style, and export through blob: URLs.
DIAGRAM_CSP = ("default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; "
               "font-src data:; connect-src blob:; frame-ancestors 'self'")


class AdminRoutes:
    def _send_static(self, file, csp, frame_option):
        body = file.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", CONTENT_TYPES[file.suffix])
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", frame_option)
        self.send_header("Content-Security-Policy", csp)
        self.end_headers()
        self.wfile.write(body)

    def _get_task_diagram(self, task_id, signature):
        """The task's Archify page for an iframe, which cannot send the token header: the path itself is signed."""
        file = report_store.reports_dir(self.server.store) / task_id / "task-diagram.html"
        file = file if file.is_file() else file.parent / "live" / file.name
        if not hmac.compare_digest(signature, task_diagram.sign(self.server.token, task_id)) or not file.is_file():
            self._reject(404, "Not found.")
        else:
            self._send_static(file, DIAGRAM_CSP, "SAMEORIGIN")

    def _get_admin(self, path):
        """Serve an admin file and return True, or return False when the path is not one."""
        signed = TASK_DIAGRAM.fullmatch(path)
        if signed:
            self._get_task_diagram(*signed.groups())
            return True
        if path == ADMIN_PREFIX:
            name, folder, csp, frame = INDEX, ADMIN_DIR, PAGE_CSP, "DENY"
        elif path.startswith(DIAGRAM_PREFIX) and DIAGRAM_NAME.fullmatch(path[len(DIAGRAM_PREFIX):]):
            name, folder, csp, frame = path[len(DIAGRAM_PREFIX):], DIAGRAM_DIR, DIAGRAM_CSP, "SAMEORIGIN"
        elif path.startswith(ADMIN_PREFIX + "/") and STATIC_NAME.fullmatch(path[len(ADMIN_PREFIX) + 1:]):
            name, folder, csp, frame = path[len(ADMIN_PREFIX) + 1:], ADMIN_DIR, PAGE_CSP, "DENY"
        else:
            return False
        file = folder / name
        if not file.is_file():
            self._reject(404, "Not found.")
        else:
            self._send_static(file, csp, frame)
        return True
