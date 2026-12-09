"""The two HTML pages served without a token: the dashboard at "/" and the legacy /runtime."""

import re

from .ui_v2 import send_v2, v2_file
from .ui_view_data import ASSET_PATH, DASHBOARD_PATH, inject_live

SKIN_DIR = ASSET_PATH.parents[2] / "ui-skin"  # Scanner Skin: local CSS, no CDN in pods


class PageRoutes:
    def _get_page(self, path):
        """Serve the page for this path and return True, or return False when it is not a page."""
        if path == "/" and DASHBOARD_PATH.is_file():
            body = inject_live(DASHBOARD_PATH.read_bytes())
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self._frame_headers()
            self.end_headers()
            self.wfile.write(body)
            return True
        v2 = v2_file(path)
        if v2:
            send_v2(self, v2)
            return True
        if path.startswith("/skin/"):
            name = path[len("/skin/"):]
            file = SKIN_DIR / name
            font = name.startswith("fonts/") and name.count("/") == 1 and file.suffix == ".woff2"
            if font and not re.fullmatch(r"[A-Za-z0-9._-]+", name[6:]) or ".." in name:
                return False
            if not font and ("/" in name or file.suffix != ".css") or not file.is_file():
                return False
            body = file.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "font/woff2" if font else "text/css; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)
            return True
        if path in ("/", "/runtime"):
            # No token in the body: a bare GET must not hand it to any local process. The page
            # reads it from the "#token=" fragment of the URL that `serve` printed.
            body = ASSET_PATH.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self._frame_headers()
            self.end_headers()
            self.wfile.write(body)
            return True
        return False
