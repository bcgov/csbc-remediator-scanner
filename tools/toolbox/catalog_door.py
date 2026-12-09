"""The Capabilities layer door for config/tools.json.

Asks the layer proxy whether this exact catalog version was accepted by a named person. Observe mode
only logs a deny. Enforce mode (CSBC_LAYER_PROXY_ENFORCE=1) turns a deny into a CatalogError, so the
caller still sees the one error type it already handles."""

from importlib import util
from pathlib import Path

from .errors import CatalogError

LAYER = "capabilities"
CATALOG_FILE = "config/tools.json"
PROXY_MODULE = "layer_proxy"
PROXY_PATH = Path(__file__).resolve().parents[1] / "layer_proxy.py"


def _load_proxy():
    """tools/ is not always importable as a package here, so load the sibling by file path."""
    spec = util.spec_from_file_location(PROXY_MODULE, PROXY_PATH)
    module = util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check_catalog_door():
    try:
        _load_proxy().require(LAYER, CATALOG_FILE)
    except PermissionError as error:
        raise CatalogError(f"capabilities door: {error}") from error
