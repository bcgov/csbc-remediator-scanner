"""Read-only bind mounts per tool: offline data from ops/tools-data, and per-app source or image archive.

Source and image scans mount only what the app's `source_scope` in config/portfolio.json names; the
approval carries that app as identity_ref `source:<app>`. No scope, no mount, no scan."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "ops" / "tools-data"
PORTFOLIO = ROOT / "config" / "portfolio.json"
SOURCE_REF = re.compile(r"source:([a-z][a-z0-9-]{0,47})\Z")
IMAGE_TARGET = "/image/image.tar"

_TRIVY = ((DATA / "trivy-cache", "/cache"),)
_STATIC = {
    "nuclei_templates": ((DATA / "nuclei-templates", "/templates"),),
    "trivy_image": _TRIVY,
    "trivy_fs": _TRIVY,
    "semgrep_src": ((DATA / "semgrep-rules", "/rules"),),
    "osv_scanner_src": ((DATA / "osv-db", "/osv-db"),),
}
SOURCE_TOOLS = ("trivy_fs", "semgrep_src", "gitleaks_src", "osv_scanner_src")
IMAGE_TOOLS = ("trivy_image",)


class SourceScopeError(ValueError):
    pass


def source_scope(app_id):
    """The app's approved source scope from the portfolio, or SourceScopeError."""
    try:
        apps = json.loads(PORTFOLIO.read_text(encoding="utf-8"))["apps"]
        scope = next(a for a in apps if a.get("id") == app_id)["source_scope"]
        if not isinstance(scope, dict):
            raise TypeError
        return scope
    except (OSError, ValueError, KeyError, TypeError, StopIteration):
        raise SourceScopeError("this app has no approved source scope") from None


def source_path(app_id):
    path = source_scope(app_id).get("path")
    if not isinstance(path, str) or not path:
        raise SourceScopeError("this app has no approved source path")
    return Path(path).expanduser()


def _app_of(identity_ref):
    match = SOURCE_REF.fullmatch(identity_ref or "")
    if match is None:
        raise SourceScopeError("a source or image scan needs an approved source scope for one app")
    return match.group(1)


def _archive(app_id):
    path = source_scope(app_id).get("image_archive")
    if not isinstance(path, str) or not path or Path(path).suffix != ".tar":
        raise SourceScopeError("this app has no approved image archive")
    path = Path(path).expanduser()
    return path if path.is_absolute() else ROOT / path


def ro_mounts(tool_id, identity_ref=None):
    """(host path, container path) pairs for a tool; source and image tools need identity_ref `source:<app>`."""
    mounts = _STATIC.get(tool_id, ())
    if tool_id in SOURCE_TOOLS:
        mounts += ((source_path(_app_of(identity_ref)), "/src"),)
    elif tool_id in IMAGE_TOOLS:
        mounts += ((_archive(_app_of(identity_ref)), IMAGE_TARGET),)
    return mounts


def ro_mount_specs(tool_id, identity_ref=None):
    """The exact read-only `--mount` values for a tool (empty for the others)."""
    return tuple(f"type=bind,source={src},target={dst},readonly" for src, dst in ro_mounts(tool_id, identity_ref))
