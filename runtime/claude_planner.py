"""DEV only: the Main Agent planner through the local Claude Code CLI (print mode, no tools).

Same bounded prompt, decision gate and output contract as the copilot planner (main_agent.py);
only the command differs. The prompt leaves this machine through the CLI login (to Anthropic),
as the copilot planner sends it to GitHub. No API key is read or stored here."""

import tempfile

from . import model_worker
from .contracts import RuntimeFault
from .main_agent import CopilotPlanner

ARGV = ("claude", "-p", "--tools", "", "--strict-mcp-config", "--no-session-persistence",
        "--disable-slash-commands", "--setting-sources", "", "--output-format", "text",
        "--system-prompt", "You are a bounded planner. Follow the instructions in the message.")


class ClaudePlanner(CopilotPlanner):
    dev = False  # ui_serve.build_server sets True only for `serve --dev`

    def ask(self, prompt):
        return model_worker.ask(prompt, argv=ARGV, cwd=tempfile.gettempdir())

    def decide(self, snapshot):
        if not self.dev:
            raise RuntimeFault("The claude planner is DEV only (serve --dev).", "planner_unavailable")
        return super().decide(snapshot)
