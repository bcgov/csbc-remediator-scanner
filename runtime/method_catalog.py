"""The one catalog of HTTP methods and scan modes, read from config/tools.json.

It is the ceiling for every app. The per-run approved scope still pins the exact values a run uses.
It reads the file and validates it with the toolbox rules; any fault raises RuntimeFault (fail closed)."""

from tools.toolbox import catalog
from tools.toolbox.errors import CatalogError

from .contracts import RuntimeFault

SAFE = frozenset({"GET", "HEAD", "OPTIONS"})  # RFC 9110 safe methods

def _raw():
    try:
        return catalog._read(catalog.DEFAULT_CATALOG)
    except CatalogError:
        raise RuntimeFault("The method catalog cannot be read.", "method_catalog_unavailable") from None


def http_methods():
    """The allowed HTTP methods, in catalog order."""
    try:
        return list(catalog.parse_http_methods(_raw().get("http_methods")))
    except CatalogError:
        raise RuntimeFault("The method catalog is invalid.", "method_catalog_unavailable") from None


def safe_methods():
    """The catalog methods that never change target state: what a run uses when none is asked for."""
    return [m for m in http_methods() if m in SAFE]


def scan_modes():
    """The named scan modes: {name: {tool, ports, max_seconds, ...}}, validated against tool limits."""
    raw = _raw()
    try:
        return dict(catalog.parse_scan_modes(raw.get("scan_modes"), raw.get("tools") or []))
    except CatalogError:
        raise RuntimeFault("The scan mode catalog is invalid.", "method_catalog_unavailable") from None
