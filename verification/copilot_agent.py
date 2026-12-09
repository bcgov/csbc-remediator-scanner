"""Run a tool-less Copilot CLI advisory in a separate, disposable container.

The advisory is never an approval, test outcome, or proof verdict. Only a
small allowlisted set of synthetic facts reaches the model provider.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile

FACTS_SCHEMA = "csbc.verification.facts/v1"
ADVISORY_SCHEMA = "csbc.verification.advisory/v1"
VERSION = "1.0.106"
_UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")


class AgentError(ValueError):
    pass


def _unique(pairs):
    output = {}
    for key, value in pairs:
        if key in output:
            raise AgentError("duplicate key")
        output[key] = value
    return output


def read_facts(path: str) -> dict:
    try:
        with open(path, "rb") as source:
            payload = source.read(8193)
        if len(payload) > 8192:
            raise AgentError("facts too large")
        value = json.loads(payload.decode("utf-8"), object_pairs_hook=_unique)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise AgentError("facts unavailable") from exc
    return validate_facts(value)


def validate_facts(value) -> dict:
    if not isinstance(value, dict) or set(value) != {"schema", "run_id", "phase", "status", "checks"}:
        raise AgentError("invalid facts")
    if value["schema"] != FACTS_SCHEMA or not isinstance(value["run_id"], str) or not _UUID.fullmatch(value["run_id"]):
        raise AgentError("invalid facts identity")
    if value["phase"] not in ("baseline", "candidate") or value["status"] not in ("confirmed", "not_reproduced", "inconclusive"):
        raise AgentError("invalid facts state")
    if not isinstance(value["checks"], list) or len(value["checks"]) > 3:
        raise AgentError("invalid checks")
    for check in value["checks"]:
        if not isinstance(check, dict) or set(check) not in ({"kind", "outcome"}, {"kind", "outcome", "http_status"}):
            raise AgentError("invalid check")
        if check["kind"] not in ("control", "probe", "execution") or check["outcome"] not in ("passed", "failed", "observed", "not_observed", "ambiguous", "incomplete"):
            raise AgentError("invalid check state")
        if "http_status" in check and (type(check["http_status"]) is not int or not 100 <= check["http_status"] <= 599):
            raise AgentError("invalid HTTP status")
    return value


def agent_environment(home: str) -> dict[str, str]:
    env = {
        "PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": home,
        "COPILOT_HOME": str(Path(home) / "copilot"), "COPILOT_AUTO_UPDATE": "false",
        "XDG_CACHE_HOME": "/opt/copilot-cache",
        "NO_COLOR": "1", "TERM": "dumb",
    }
    model = os.environ.get("COPILOT_MODEL", "")
    if model:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,79}", model):
            raise AgentError("invalid model")
        env["COPILOT_MODEL"] = model
    if os.environ.get("CSBC_SYNTHETIC_PROVIDER") == "1":
        # This fixed, non-routable test name is available only on a dedicated
        # synthetic network; issue text cannot choose a model endpoint.
        env.update({"COPILOT_OFFLINE": "true", "COPILOT_PROVIDER_BASE_URL": "http://fake-model:8080/v1", "COPILOT_MODEL": model or "synthetic-stub"})
    else:
        token = os.environ.get("COPILOT_GITHUB_TOKEN", "")
        if not token:
            raise AgentError("provider credential unavailable")
        env["COPILOT_GITHUB_TOKEN"] = token
    return env


def advise(facts: dict, *, executable: str = "/usr/local/bin/copilot") -> dict:
    facts = validate_facts(facts)
    if not hasattr(os, "geteuid") or os.geteuid() == 0 or os.getgid() == 0 or 0 in os.getgroups():
        raise AgentError("non-root provider container required")
    prompt = (
        "You are the verification assistant. Explain the synthetic lab facts below in two or three short sentences. "
        "The deterministic verifier owns the result. Do not claim authorization, invent observations, declare a fix closed, "
        "recommend active testing, invoke tools, or publish anything. Say that a human must review the result. Facts: "
        + json.dumps(facts, sort_keys=True, separators=(",", ":"))
    )
    with tempfile.TemporaryDirectory(prefix="csbc-copilot-", dir="/tmp") as home:
        env = agent_environment(home)
        try:
            version = subprocess.run([executable, "--version"], env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=30, check=False, text=True)
            if version.returncode != 0 or not re.search(rf"^GitHub Copilot CLI {re.escape(VERSION)}\.(?:\r?\n|$)", version.stdout):
                raise AgentError("unsupported provider version")
            args = [executable, "--no-auto-update", "--disable-client-telemetry", "--no-custom-instructions",
                    "--disable-builtin-mcps", "--no-ask-user", "--sync-session=off", "--log-level", "none",
                    "--available-tools=__none__", "--deny-tool=shell,write,read,url,memory", "--stream", "off", "--silent", "-p", prompt]
            with tempfile.TemporaryFile(dir=home) as output:
                process = subprocess.Popen(args, cwd=home, env=env, stdin=subprocess.DEVNULL, stdout=output,
                                           stderr=subprocess.DEVNULL, start_new_session=True)
                try:
                    returncode = process.wait(timeout=120)
                except subprocess.TimeoutExpired as exc:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
                    raise AgentError("provider timed out") from exc
                output.seek(0)
                payload = output.read(8193)
            if returncode != 0 or len(payload) > 8192:
                raise AgentError("provider failed")
            answer = payload.decode("utf-8").strip()
            token = env.get("COPILOT_GITHUB_TOKEN", "")
            if not answer or any(ord(char) < 32 and char not in "\n\r\t" for char in answer) or (token and token in answer):
                raise AgentError("provider output unavailable")
        except (OSError, UnicodeError, subprocess.TimeoutExpired) as exc:
            raise AgentError("provider unavailable") from exc
    return {"schema": ADVISORY_SCHEMA, "run_id": facts["run_id"], "status": "completed", "provider": "copilot-cli", "provider_version": VERSION, "text": answer}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Create a private Copilot advisory about synthetic verification facts")
    parser.add_argument("--facts", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args(argv)
    try:
        facts = read_facts(args.facts)
        result = advise(facts)
        exit_code = 0
    except AgentError as exc:
        # AgentError messages are fixed strings, never provider output or inputs.
        result = {"schema": ADVISORY_SCHEMA, "status": "blocked", "provider": "copilot-cli", "reason": str(exc).replace(" ", "_")}
        exit_code = 3
    try:
        root = Path(args.output_dir)
        if not root.is_dir() or root.is_symlink():
            raise OSError("invalid output root")
        destination = root / "advisory.json"
        fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(result, stream, sort_keys=True, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
    except OSError:
        print("Unable to persist advisory.", file=sys.stderr)
        return 4
    print(json.dumps({"status": result["status"], "advisory_path": str(destination)}))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
