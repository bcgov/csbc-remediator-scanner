#!/usr/bin/env python3

from pathlib import Path
import shutil
import subprocess
import json
import os
import tempfile
import requests

from tools.run_record import RunRecord
from tools.engine import Engine, Invocation
from tools import layer_read

ROOT = Path(__file__).parent

LOCAL_CONFIG = ROOT / ".agentic.local.json"
HARNESS_FILES = ["identity/AGENTS.md", "CONTEXT.md", "governance/rules.md"]
# The layer door (tools/layer_proxy.py) covers these; governance stays human-only and outside it.
HARNESS_LAYERS = {"identity/AGENTS.md": "identity", "CONTEXT.md": "workflow"}
STARTUP_MESSAGE = (
    "Welcome. Introduce yourself, show the startup menu, and ask the one-session "
    "autonomy opt-in defined in AGENTS.md."
)


def greeting_prompt(run_context=None):
    prompt = (
        "You are the CSBC Remediator Scanner. Reply in English only. Greet the user now in one short message: "
        "introduce yourself, show the startup options, and ask the single session-autonomy opt-in defined in AGENTS.md. "
        "The opt-in is not authorization for any target request, active test, or application change. "
        "Do not repeat the opt-in question in this session. "
        "Do not list internal files, metrics, installed programs, cluster resources or architecture. "
        "Do not start a stage, run a tool or change a file during this greeting. "
        "For subsequent work, read CONTEXT.md and governance/rules.md before acting, then load "
        "only the applicable stage instructions and application knowledge. "
        "Running-application assessment is the default mode; source-only analysis requires "
        "the user's explicit selection. The startup menu is authoritative for these choices. "
        "Do not load README.md, diagrams, laboratory reports or benchmark answers by default. "
        "Development documentation remains available when the user explicitly asks to work on it."
    )
    if run_context is not None:
        prompt += (
            f" Development run ID: {run_context.run_id}. "
            f"Local records: {run_context.directory}. "
            "After the greeting, read tools/run-records.md before assessment work. "
            "Record concise action/decision summaries, evidence references and limits, "
            "not private reasoning, raw traffic or secrets. Owner approval stays separate. "
            "This context does not authorize actions or select or advance a stage."
        )
    return prompt


def available_providers():
    """List only the providers this machine can run."""
    providers = []

    if shutil.which("copilot"):
        providers.append(("Copilot Cloud", launch_copilot))

    if LOCAL_CONFIG.exists():
        providers.append(("Local chat (no tool execution)", launch_qwen))

    return providers


def select_provider(providers):
    print()
    print("=====================================")
    print("  CSBC Remediator Scanner")
    print("=====================================")
    print()
    print("Welcome. Select a model provider.")
    print()

    for number, (name, _) in enumerate(providers, 1):
        print(f"{number}) {name}")
    print()

    return input("Selection: ").strip()


def load_harness():
    context = []

    for name in HARNESS_FILES:
        file = ROOT / name
        if not file.is_file():
            raise FileNotFoundError(f"Required runtime instructions missing: {file}")
        if name in HARNESS_LAYERS:  # the door observes by default; CSBC_LAYER_PROXY_ENFORCE=1 enforces
            instructions = layer_read.read_text(HARNESS_LAYERS[name], name, root=ROOT)
        else:
            instructions = file.read_text(encoding="utf-8")
        if not instructions.strip():
            raise ValueError(f"Required runtime instructions empty: {name}")
        context.append(f"# Source: {name}\n\n{instructions}")

    return "\n\n".join(context)


def launch_copilot(run_context=None):
    print("Starting Copilot...", flush=True)
    print()

    environment = dict(os.environ)
    if run_context is not None:
        environment.update(run_context.environment())
    with tempfile.TemporaryDirectory(prefix=".csbc-startup-", dir=ROOT) as directory:
        Path(directory, "AGENTS.md").write_text(greeting_prompt(run_context), encoding="utf-8")
        existing = environment.get("COPILOT_CUSTOM_INSTRUCTIONS_DIRS", "")
        environment["COPILOT_CUSTOM_INSTRUCTIONS_DIRS"] = ",".join(
            path for path in (existing, os.path.relpath(directory, ROOT)) if path
        )
        if environment.get("WSL_DISTRO_NAME"):
            # WSL needs explicit forwarding when Copilot is a Windows executable.
            shared = environment.get("WSLENV", "").split(":")
            for name in ("COPILOT_CUSTOM_INSTRUCTIONS_DIRS", "CSBC_RUN_ID", "CSBC_RUN_DIR"):
                if not any(entry.partition("/")[0] == name for entry in shared):
                    shared.append(name)
            environment["WSLENV"] = ":".join(filter(None, shared))
        subprocess.run(
            ["copilot", "--banner", "-C", str(ROOT), "-i", STARTUP_MESSAGE],
            check=True, env=environment,
        )


def ask_model(config, history):
    response = requests.post(
        f"{config['baseUrl']}/chat/completions",
        json={"model": config["model"], "messages": history},
        timeout=120
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"]


def recorded_model_request(config, history, run_context):
    return Engine(run_context).execute(
        Invocation(
            "agentic.py", "launcher",
            limits="Chat only. No tool execution or assessment coverage.",
        ),
        lambda: ask_model(config, history),
    )


def launch_qwen(run_context=None):

    with open(LOCAL_CONFIG, encoding="utf-8") as f:
        config = json.load(f)

    context = load_harness()
    history = [{"role": "system", "content": context}]

    print("Starting local model...")
    print(f"Model: {config['model']}")
    print("Chat only: this provider cannot read files or execute tools.")
    print()

    history.append({"role": "user", "content": greeting_prompt()})
    try:
        hello = recorded_model_request(config, history, run_context)
        history.append({"role": "assistant", "content": hello})
        print(hello)
        print()
    except requests.RequestException as error:
        history.pop()
        print(f"Local model unreachable: {error}\n")

    while True:

        prompt = input("> ")

        if prompt.lower() in ["exit", "quit"]:
            break

        history.append({"role": "user", "content": prompt})

        try:
            answer = recorded_model_request(config, history, run_context)
        except requests.RequestException as error:
            history.pop()
            print(f"\nLocal model unreachable: {error}\n")
            continue

        history.append({"role": "assistant", "content": answer})

        print()
        print(answer)
        print()


def main():

    providers = available_providers()

    if not providers:
        print("No provider available.")
        print("Install the Copilot CLI, or copy config/agentic.local.example.json to .agentic.local.json.")
        return 1

    choice = select_provider(providers)

    if choice.isdigit() and 1 <= int(choice) <= len(providers):
        print("Loading agent context...", flush=True)
        try:
            load_harness()
        except (OSError, ValueError, UnicodeError) as error:
            print(f"Cannot start: {error}")
            return 1
        _, launch = providers[int(choice) - 1]
        provider = "local-chat" if launch is launch_qwen else "hosted"
        try:
            run = RunRecord.create(ROOT / "ops" / "runs", provider)
        except (OSError, ValueError, UnicodeError) as error:
            print(f"Cannot create run record ({type(error).__name__}); provider not started.")
            return 1
        try:
            launch(run_context=run)
        except (OSError, ValueError, UnicodeError, subprocess.CalledProcessError,
                requests.RequestException, EOFError, KeyboardInterrupt) as error:
            run.append({
                "kind": "lifecycle", "stage": "launcher", "status": "failed",
                "tool": "agentic.py", "summary": "Provider session stopped with an error.",
                "error": type(error).__name__,
                "limits": "No exception payload or provider output is recorded.",
            })
            print(f"Provider stopped ({type(error).__name__}); "
                  f"inspect ops/runs/{run.run_id}/events.jsonl.")
            return 1
        run.append({
            "kind": "lifecycle", "stage": "launcher", "status": "completed",
            "tool": "agentic.py", "summary": "Provider session exited.",
            "limits": "Provider exit is not stage completion or owner acceptance.",
        })
        return 0
    else:
        print("Invalid option")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())