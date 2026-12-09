"""The request handler: dispatches GET and POST to the route groups, in the order that keeps
auth, the Host check and the Origin check in front of every API route."""

from http.server import BaseHTTPRequestHandler
import sqlite3

from . import agent_models, telemetry
from .contracts import RuntimeFault
from .live_bundle import read_bundle
from .ui_admin_post import AdminPostRoutes
from .ui_admin_routes import AdminRoutes
from .ui_api_get import ApiGetRoutes
from .ui_dev_post import DevPostRoutes
from .ui_http import HttpCore
from .ui_pages import PageRoutes
from .ui_task_launch import TaskLaunchRoutes
from .ui_task_post import TaskPostRoutes

BUSY = "The engine storage is busy or unavailable; try again."


class Handler(HttpCore, PageRoutes, AdminRoutes, AdminPostRoutes, ApiGetRoutes, DevPostRoutes, TaskPostRoutes,
              TaskLaunchRoutes, BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            self._get()
        except (sqlite3.Error, OSError):
            self._reject(503, BUSY)

    def _get(self):
        if not self._host_ok():
            return
        path = self._path()
        if path == "/live.js":
            try:
                body = read_bundle()
            except OSError:
                self._reject(404, "live.js not found.")
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/javascript; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)
            return
        if self._get_page(path) or self._get_admin(path):
            return
        if (path.startswith("/api/dev/") or path == "/api/metrics") and not self.server.dev:
            self._reject(404, "Not found.")  # before auth: the tab cannot be probed
            return
        if not self._authorized():
            self._reject(401, "Missing or invalid Authorization header.")
            return
        if path == "/api/metrics":
            self._send_json(200, telemetry.build(self.server.store))
            return
        if path == "/api/dev/agent-models":
            self._send_json(200, agent_models.view())
            return
        self._get_api(path)

    def do_POST(self):
        try:
            self._post()
        except (sqlite3.Error, OSError):
            self._reject(503, BUSY)

    def _post(self):
        if not self._host_ok():
            return
        path = self._path()
        if path.startswith("/api/dev/") and not self.server.dev:
            self._reject(404, "Not found.")  # before auth: the tab cannot be probed
            return
        if not self._authorized():
            self._reject(401, "Missing or invalid Authorization header.")
            return
        if self.headers.get("Origin") != self.server.origin:
            self._reject(403, "Origin header does not match this server.")
            return
        if path.startswith("/api/admin/"):
            self._admin_post(path)
            return
        if path.startswith("/api/dev/"):
            try:
                self._dev_post(path)
            except RuntimeFault as error:
                self._reject(400, str(error))
            return
        self._task_post(path)
