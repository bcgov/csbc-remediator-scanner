"""DEV live check of the WSL Copilot CLI: ONE real prompt that must echo a random nonce."""

import glob, json, re, secrets, subprocess, tempfile, time
from datetime import datetime, timezone
from pathlib import Path

from . import admin_write, agent_models
from .contracts import RuntimeFault

CLI_GLOB = str(Path.home() / ".cache" / "copilot-sdk" / "cli" / "*" / "copilot")
RESULT = Path("evidence") / "copilot_check.json"
LOGIN_RE = re.compile(r"(?:logged in as|authenticated as|login[\"']?\s*[:=])\s*[\"']?(?:user\s+)?([A-Za-z0-9][A-Za-z0-9-]{0,38})", re.I)
AUTH_WORDS = ("not authenticated", "no authentication", "copilot login", "not logged in", "gh auth login")
FIELDS = ("state", "binary", "version", "github_login", "github_login_source", "model", "nonce", "nonce_echoed",
          "latency_ms", "exit_code", "stderr_tail", "checked_at", "checked_by", "evidence_path")


def binary():
    found = sorted(glob.glob(CLI_GLOB), key=lambda p: [int(x) if x.isdigit() else 0 for x in re.split(r"[.\-]", Path(p).parent.name)])
    return found[-1] if found else ""


def _run(argv, cwd, timeout):
    return subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout, check=False, cwd=cwd)


def _login(log_dir):
    for log in sorted(Path(log_dir).glob("*.log")):
        for line in log.read_text(errors="replace").splitlines():
            match = LOGIN_RE.search(line)
            if match and "token" not in line.lower():
                return match.group(1), f"CLI log line ({log.name})"
    return "", "not exposed by CLI"


def _model(stdout):
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        found = (event.get("data") or {}).get("model") if isinstance(event, dict) else None
        if isinstance(found, str) and found:
            return found
    return ""


def _scrub(text):
    return re.sub(r"(gh[pousr]_|github_pat_)[A-Za-z0-9_]+|(?i:bearer)\s+\S+", "[redacted]", text or "")


def last(root):
    try:
        return json.loads((Path(root) / RESULT).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"state": "never_tested", **{k: "" for k in FIELDS[1:]}, "nonce_echoed": False,
                "latency_ms": 0, "exit_code": None}


def check(root, name):
    out = {k: "" for k in FIELDS}
    out.update(binary=binary(), nonce=secrets.token_hex(6), nonce_echoed=False, latency_ms=0, exit_code=None,
               github_login_source="not exposed by CLI", checked_by=name, evidence_path=str(RESULT),
               checked_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    if not out["binary"]:
        out["state"] = "not_installed"
    else:
        with tempfile.TemporaryDirectory() as cwd, tempfile.TemporaryDirectory() as logs:
            out["version"] = "".join(_run([out["binary"], "--version"], cwd, 20).stdout.splitlines()[:1])
            chosen = agent_models.selected("copilot")
            prompt = f"Reply with exactly this text and nothing else: CSBC-PING-{out['nonce']}"
            argv = [out["binary"], "-p", prompt, "--output-format", "json", "--no-ask-user", "--no-color", "--model", chosen,
                    "--log-dir", logs, "--log-level", "info", "--deny-tool=shell", "--deny-tool=write"]
            start = time.monotonic()
            try:
                done = _run(argv, cwd, 90)
                out.update(exit_code=done.returncode, stderr_tail=_scrub(done.stderr)[-500:])
                out["nonce_echoed"] = f"CSBC-PING-{out['nonce']}" in done.stdout
                out["model"] = _model(done.stdout) or chosen
            except (OSError, subprocess.TimeoutExpired) as error:
                out["stderr_tail"] = _scrub(f"{type(error).__name__}: {error}")[-500:]
            out["latency_ms"] = int((time.monotonic() - start) * 1000)
            out["github_login"], out["github_login_source"] = _login(logs)
        ok = out["exit_code"] == 0 and out["nonce_echoed"]
        auth = any(w in out["stderr_tail"].lower() for w in AUTH_WORDS)
        out["state"] = "connected" if ok else "not_authenticated" if auth else "error"
    (Path(root) / RESULT).parent.mkdir(parents=True, exist_ok=True)
    admin_write.write_json_atomic(Path(root) / RESULT, out)
    admin_write.audit("copilot_check", name, {"state": out["state"], "exit_code": out["exit_code"],
                                              "latency_ms": out["latency_ms"]})
    return out


def handle(root, data):
    name = data.get("name")
    if not isinstance(name, str) or not admin_write.APPROVER_NAME.fullmatch(name.strip()):
        raise RuntimeFault(admin_write.NAME_RULE, "invalid_request")
    return check(root, name.strip())
