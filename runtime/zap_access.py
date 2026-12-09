"""DEV: optional per-app ZAP access from config/portfolio.json.

"auth" {token_url, client_id, username, password_file | password_env}: one password-grant token per
ZAP run, sent by ZAP as 'Authorization: Bearer <token>'. The password lives outside the repository
(a local file or an env var); the token is never logged or stored, only set for the docker call.
"openapi_path": a public API spec ZAP opens first (when the route is "/") so its spider sees the routes.
"""

import json
import os
import time
import urllib.parse
import urllib.request
import contextlib
from contextlib import contextmanager
from pathlib import Path

from . import portfolio
from .contracts import RuntimeFault
from tools.toolbox.runner import ZAP_AUTH_ENV

REPO = Path(__file__).resolve().parents[1]
GARAGE_AUTH_ENV = "GARAGE2_AUTH_HEADER"  # Garage 2.0 sends it as the Authorization header (crates/garage2-rs fetch.rs)
LOOPBACK = ("127.0.0.1", "localhost")


def _app(app_id):
    return next((a for a in portfolio.load()["apps"] if a.get("id") == app_id), {})


def _password(auth):
    if auth.get("password_env") and os.environ.get(auth["password_env"]):
        return os.environ[auth["password_env"]]
    path = Path(os.path.expanduser(str(auth.get("password_file") or ""))).resolve()
    if not auth.get("password_file") or path == REPO or REPO in path.parents:
        raise RuntimeFault("The scan login needs a password file outside the repository.", "scan_login_failed")
    return path.read_text(encoding="utf-8").strip()


def header_value(app_id):
    """'Bearer <token>' for an app with an auth block, else None. Any fault is a refusal, never echoed."""
    auth = _app(app_id).get("auth")
    if not auth:
        return None
    url = urllib.parse.urlsplit(str(auth.get("token_url") or ""))
    if url.scheme != "http" or url.hostname not in LOOPBACK:
        raise RuntimeFault("The scan login token URL must be an http loopback address.", "scan_login_failed")
    body = urllib.parse.urlencode({"grant_type": "password", "client_id": auth.get("client_id", ""),
                                   "username": auth.get("username", ""), "password": _password(auth)}).encode()
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url.geturl(), body, timeout=30) as response:
                return "Bearer " + json.load(response)["access_token"]
        except Exception:
            if attempt == 3:
                break
            with contextlib.suppress(OSError):  # asks csbc_oc_tunnels.sh to restart this port-forward
                (REPO / "ops" / "runtime" / f"oc_restart_{url.port}").touch()
            time.sleep((5, 15, 30)[attempt])  # backoff between the 4 token attempts
    raise RuntimeFault("The scan login failed (token request).", "scan_login_failed") from None


@contextmanager
def zap_login(tool_id, task):
    """Set the ZAP login header for this one toolbox call only (the toolbox passes it by name to docker)."""
    value = header_value((task or {}).get("app")) if str(tool_id).startswith("zap") else None
    if value:
        os.environ[ZAP_AUTH_ENV] = value
    try:
        yield
    finally:
        os.environ.pop(ZAP_AUTH_ENV, None)


def seed_args(task, tool=None):
    """('--set', 'target_url=<spec url>') when the app names an openapi_path and the route is "/"; the
    toolbox and the Rust gate re-check it (same origin, inside the approved route). DEV: zap_full_active
    also gets openapi_url=<spec url> (ZAP -z -openapiurl) so the active scan sees the API routes."""
    scope = (task.get("approval") or {}).get("scope") or {}
    url = str((scope.get("target") or {}).get("url") or "")
    path = _app(task.get("app")).get("openapi_path")
    if not path or scope.get("route") != "/" or not url.endswith("/"):
        return ()
    spec = f"{url[:-1]}{path}"
    extra = ("--set", f"openapi_url={spec}") if tool == "zap_full_active" else ()
    return ("--set", f"target_url={spec}", *extra)


def garage_env(task, env):
    """Garage 2.0 verify: the same app login as ZAP, one token per verify run. It reaches docker by name
    only ('--env GARAGE2_AUTH_HEADER' in the verify argv); with no auth block the variable stays unset."""
    value = header_value((task or {}).get("app"))
    return {**env, GARAGE_AUTH_ENV: value} if value else env


def active_route(task, tool, route):
    """Engine rule (director): zap_full_active on an app with openapi_path scans "/" so the spec is fed."""
    return "/" if tool == "zap_full_active" and _app(task.get("app")).get("openapi_path") else route
