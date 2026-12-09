"""The Rust recording proxy and the Garage result/traffic readers."""

import ipaddress
import json
import os
import signal
import socket
import subprocess
import time
from pathlib import Path
from .contracts import RuntimeFault
from .capability_base import LAB_HOST, LAB_PORT, VERIFY_NETWORK, _minimal_env


def _docker_value(args):
    try:
        done = subprocess.run(["docker", *args], shell=False, capture_output=True, text=True,
                              timeout=10, env=_minimal_env())
        return ipaddress.ip_address(done.stdout.strip()).compressed if done.returncode == 0 else None
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def _start_proxy(tmp, lab, max_seconds, extra=()):
    """Start the Rust recording proxy on the verify network's gateway address and return
    (process, gateway). Garage resolves the lab host to that address (--add-host), so its two
    requests pass through the proxy to the real lab container. Loopback would be unreachable
    from the container, hence the gateway. Fails closed: no proxy, no verification."""
    unavailable = RuntimeFault("The recording proxy is unavailable.", "verify_unavailable")
    binary = Path(__file__).resolve().parents[1] / "crates" / "proxy-rs" / "target" / "release" / "csbc-recording-proxy"
    gateway = _docker_value(["network", "inspect", VERIFY_NETWORK, "--format",
                             "{{(index .IPAM.Config 0).Gateway}}"])
    lab_ip = _docker_value(["inspect", lab, "--format",
                            '{{(index .NetworkSettings.Networks "%s").IPAddress}}' % VERIFY_NETWORK])
    if not binary.is_file() or not gateway or not lab_ip:
        raise unavailable
    out_dir = os.path.join(tmp, "proxy")
    os.mkdir(out_dir, 0o700)
    argv = [str(binary), "--target-host", lab_ip, "--target-port", str(LAB_PORT), "--pinned-host", LAB_HOST,
            "--out-dir", out_dir, "--bind-host", gateway, "--bind-port", str(LAB_PORT),
            "--max-seconds", str(max_seconds + 10), *extra]
    try:
        process = subprocess.Popen(argv, shell=False, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   env=_minimal_env())
    except OSError:
        raise unavailable
    for _ in range(50):
        if process.poll() is not None:
            break
        try:
            socket.create_connection((gateway, LAB_PORT), timeout=0.2).close()
            return process, gateway
        except OSError:
            time.sleep(0.1)
    _stop_proxy(process)
    raise unavailable


def _stop_proxy(process):
    if process.poll() is None:
        process.send_signal(signal.SIGINT)  # the proxy shuts down cleanly on SIGINT
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def _read_traffic(tmp):
    """Method, path, status and body hash/size only; the proxy never stored a body."""
    traffic = []
    try:
        with open(os.path.join(tmp, "proxy", "proxy-records.jsonl"), encoding="utf-8") as handle:
            for line in handle.readlines()[:20]:
                record = json.loads(line)
                body = record["response"]["body"]
                traffic.append({"method": record["method"], "path": record["path"],
                                "status": record["status"], "body_sha256": body["sha256"],
                                "bytes": body["bytes"]})
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return traffic


def _read_result(out_dir):
    """The single Garage result.json, bounded to 64 KiB; None when absent or unusable."""
    files = list(Path(out_dir).glob("*/result.json"))
    if len(files) != 1 or files[0].is_symlink():
        return None
    try:
        with open(files[0], "rb") as handle:
            data = handle.read(65537)
        if len(data) > 65536:
            return None
        result = json.loads(data.decode("utf-8"))
    except (OSError, ValueError):
        return None
    return result if isinstance(result, dict) else None
