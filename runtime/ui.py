"""A local, single-operator HTTP page for the dual-graph runtime: one HTML page served at
"/", plus a small JSON API the page's own JS calls with fetch(). Standard library only;
bound to 127.0.0.1 only; never calls Docker or a subprocess (capabilities.py already owns
that boundary).

Token: generated fresh in memory at process startup (`secrets.token_hex(32)`), never written
to disk and never logged; DEV (`--dev`) only keeps one token in <data_dir>/ui_token (0600,
gitignored), so the link survives a restart. GET / cannot itself require the header (a browser navigating to a
plain URL cannot attach one), so the server instead templates the current token into that one
response, as a page-local JS variable (not a cookie, not a query string); `serve()` also prints
the same token on the URL's fragment, for a human to open directly. Every /api/* route refuses
a request whose Authorization header does not carry this exact token; "/" needs no such check,
since it holds nothing a visitor could not already get by asking for it.
"""

# This module keeps every name it ever exported; the code lives in the ui_*.py modules.
from .ui_handler import Handler  # noqa: F401
from .ui_http import LOG, MAX_BODY_BYTES  # noqa: F401
from .ui_serve import UIServer, build_server, serve  # noqa: F401
from .ui_view_data import (APPROVER_LABEL, ASSET_PATH, CSP_META, DASHBOARD_PATH,  # noqa: F401
                           GATE_BINARY, LAYERS, PROVIDERS_CONFIG, PROXY_BINARY, ROOT,
                           flat_graph, graph_extras, inject_live, layers_payload)
