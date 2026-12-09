"""Python side of the layer proxy (crates/layer-proxy-rs, binary csbc-layer-proxy).

Before a layer file is read, ask the Rust door whether that exact version was accepted by a named
person (config/layer-versions.json). The one subprocess here runs that binary as a list argv (never a
shell), with a hard timeout, a capped stdout and a minimal environment.

Two modes, like the Rust toolbox gate. By default it OBSERVES: the door writes the read log and a
deny is only reported. With CSBC_LAYER_PROXY_ENFORCE=1 a deny stops the read. Any fault (no binary,
bad output, timeout) is a deny, so enforcing fails closed."""

import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BINARY = ROOT / "crates" / "layer-proxy-rs" / "target" / "release" / "csbc-layer-proxy"
MANIFEST = ROOT / "config" / "layer-versions.json"
READ_LOG = ROOT / "ops" / "runtime" / "layer-reads.jsonl"
ENFORCE_ENV = "CSBC_LAYER_PROXY_ENFORCE"
ENFORCE_ON = "1"
TIMEOUT_SECONDS = 10
MAX_STDOUT_BYTES = 64 * 1024
PROXY_ERROR = "ProxyError"


def _deny(kind, reason):
    return {"verdict": "deny", "kind": kind, "reason": str(reason)[:200]}


def check(layer, relative_path, binary=BINARY, root=ROOT):
    """The door's verdict for one layer file. Never raises: every fault is a deny."""
    argv = [str(binary), "check", "--layer", layer, "--file", relative_path, "--root", str(root),
            "--manifest", str(MANIFEST), "--read-log", str(READ_LOG)]
    try:
        done = subprocess.run(argv, shell=False, capture_output=True, timeout=TIMEOUT_SECONDS,
                              stdin=subprocess.DEVNULL, env={})
        if len(done.stdout) > MAX_STDOUT_BYTES:
            return _deny(PROXY_ERROR, "output too large")
        verdict = json.loads(done.stdout.decode("utf-8"))
        return verdict if verdict.get("verdict") in ("allow", "deny") else _deny(PROXY_ERROR, "bad verdict")
    except (OSError, ValueError, subprocess.SubprocessError, AttributeError) as error:
        return _deny(PROXY_ERROR, type(error).__name__)


def require(layer, relative_path, **kwargs):
    """check(), and in enforce mode raise PermissionError on a deny. Returns the verdict."""
    verdict = check(layer, relative_path, **kwargs)
    if verdict["verdict"] != "allow" and os.environ.get(ENFORCE_ENV) == ENFORCE_ON:
        raise PermissionError(f"{layer} file {relative_path} was not accepted ({verdict.get('kind')}).")
    return verdict
