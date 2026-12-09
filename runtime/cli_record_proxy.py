"""`runtime record-proxy`: run the Rust recording proxy in front of the synthetic lab."""

from pathlib import Path
import subprocess
import sys
import time

from .capabilities import LAB_HOST, LAB_PORT


def _proxy_binary_path():
    """Test seam: production locates the real Rust binary; tests override this name."""
    path = (Path(__file__).resolve().parents[1] / "crates" / "proxy-rs" / "target" /
            "release" / "csbc-recording-proxy")
    if not path.exists():
        raise OSError(f"{path} not found; build it with "
                      f"'cargo build --release --manifest-path crates/proxy-rs/Cargo.toml'")
    return path


def _run_proxy_binary(argv):
    """Test seam: production runs the real binary in the foreground and relays its exit
    code; tests override this name instead of spawning a real process."""
    return subprocess.run(argv).returncode


def record_proxy(args):
    """Record HTTP exchanges between the toolbox proxy and the synthetic lab, via the Rust
    csbc-recording-proxy binary. The target is always LAB_HOST/LAB_PORT; --lab-container only
    labels the private output directory. The binary itself prints the records path, the bound
    port and the final exchange count, and handles its own SIGINT/limit shutdown."""
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    out_dir = args.data_dir / "record-proxy" / f"{stamp}-{args.lab_container}"
    out_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        binary = _proxy_binary_path()
    except OSError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    argv = [str(binary), "--target-host", LAB_HOST, "--target-port", str(LAB_PORT),
            "--out-dir", str(out_dir), "--bind-port", str(args.port),
            "--max-seconds", str(args.max_seconds)]
    try:
        return _run_proxy_binary(argv)
    except OSError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
