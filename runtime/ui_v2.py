"""Static serving of the built React UI (ui-web) at /v2: index.html plus hashed assets."""

import re
from pathlib import Path

V2_DIR = Path(__file__).resolve().parent / "ui_assets" / "v2"
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".woff2": "font/woff2",
         ".png": "image/png", ".map": "application/json"}


def v2_file(path):
    """Map a request path to a file under V2_DIR, or None when it is not a safe /v2 path."""
    if path in ("/v2", "/v2/"):
        name = "index.html"
    elif path.startswith("/v2/assets/") and re.fullmatch(r"[A-Za-z0-9._-]+", path[len("/v2/assets/"):]):
        name = "assets/" + path[len("/v2/assets/"):]
    else:
        return None
    file = V2_DIR / name
    return file if file.is_file() and ".." not in name else None


def send_v2(handler, file):
    body = file.read_bytes()
    handler.send_response(200)
    handler.send_header("Content-Type", TYPES.get(file.suffix, "application/octet-stream"))
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("X-Content-Type-Options", "nosniff")
    if file.suffix == ".html":
        handler.send_header("Cache-Control", "no-store")
        handler._frame_headers()
    else:
        handler.send_header("Cache-Control", "public, max-age=31536000, immutable")
    handler.end_headers()
    handler.wfile.write(body)
