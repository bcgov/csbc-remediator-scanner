"""Read a layer file through the layer proxy.

The proxy is asked first (layer_proxy.require). In observe mode a deny is only logged and the read
goes on; in enforce mode require() raises and nothing is read. Paths that are absolute, contain
"..", or resolve outside the root are refused with ValueError before the proxy is consulted."""

from pathlib import Path, PurePosixPath, PureWindowsPath

try:
    from tools import layer_proxy
except ImportError:  # run as a script from inside tools/
    import layer_proxy

ENCODING = "utf-8"
PARENT_SEGMENT = ".."


def _safe_path(relative_path, root):
    """The resolved file path under root, or ValueError."""
    if not isinstance(relative_path, str) or not relative_path:
        raise ValueError("relative_path must be a non-empty string")
    if PurePosixPath(relative_path).is_absolute() or PureWindowsPath(relative_path).anchor:
        raise ValueError("relative_path must not be absolute")
    if PARENT_SEGMENT in relative_path.replace("\\", "/").split("/"):
        raise ValueError("relative_path must not contain '..'")
    base = Path(root).resolve()
    target = (base / relative_path).resolve()
    if base != target and base not in target.parents:
        raise ValueError("relative_path resolves outside the root")
    return target


def read_text(layer, relative_path, root=layer_proxy.ROOT):
    """Ask the proxy about the file, then return its UTF-8 text."""
    target = _safe_path(relative_path, root)
    layer_proxy.require(layer, relative_path, root=root)
    return target.read_text(encoding=ENCODING)
