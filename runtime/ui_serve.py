"""The server object and the `python3 -m runtime serve` entry point."""

from http.server import ThreadingHTTPServer
import os
from pathlib import Path
import re
import secrets

from .contracts import RuntimeFault
from . import dev_subject
from .dev_lab_auto import LabAuto
from .dev_settings import DevSettings
from .engine import Engine
from .store import Store
from .ui_handler import Handler
from .ui_http import LOG


class UIServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, store, token, address, dev=False):
        super().__init__(address, Handler)
        self.dev = dev
        self.engine = None  # set by build_server: the one long-lived Engine
        self.store = store
        self.token = token
        self.origin = f"http://127.0.0.1:{self.server_port}"


def dev_token(data_dir):
    """DEV only: one token kept in <data_dir>/ui_token (gitignored, 0600), so the link
    survives a restart; a missing or malformed file gets a fresh token."""
    path = Path(data_dir) / "ui_token"
    if path.is_file() and re.fullmatch(r"[0-9a-f]{64}", path.read_text().strip()):
        return path.read_text().strip()
    token = secrets.token_hex(32)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as handle:
        handle.write(token)
    return token


def build_server(data_dir, port=0, dev=False):
    """Open the store and bind the server; does not serve yet. Split out so tests can run
    `serve_forever` on a background thread instead of blocking in the foreground."""
    store = Store(data_dir)
    token = dev_token(data_dir) if dev else secrets.token_hex(32)
    try:
        server = UIServer(store, token, ("127.0.0.1", port), dev)
    except BaseException:
        store.close()
        raise
    server.engine = Engine(store)
    server.engine.lab_auto = LabAuto(data_dir) if dev else None
    if dev and server.engine.lab_auto.standing_allowed:
        dev_subject.set_enabled(store.root, True)  # the 99 DEV subject switch starts ON in DEV
    server.engine.dev_settings = DevSettings(store) if dev else None
    server.engine.planners["claude"].dev = dev  # the claude planner runs only with --dev
    server.engine.start()
    return server


def serve(data_dir, port=0, dev=False):
    """`python3 -m runtime serve` entry point: build, print the URL once, then block."""
    server = build_server(data_dir, port, dev)
    print(f"http://127.0.0.1:{server.server_port}/#token={server.token}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()
        try:
            server.engine.close()  # before the store: the engine thread still uses it
        except RuntimeFault as error:
            LOG.warning("Engine did not drain in time (a scan may still be running): %s", error)
        else:
            server.store.close()  # only when the engine is gone; otherwise its thread still needs it
        finally:
            server.server_close()
    return 0
