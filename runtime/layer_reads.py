"""The Engine's reads of the Identity, Knowledge and Workflow files, through the layer door.

At the start of a task the Engine asks the door about each file the agent's layers rest on: the
identity files (AGENTS.md, manifesto), the knowledge index and notes, and the contract of the
task's current stage. The door hashes the file and checks it against config/layer-versions.json. Only verdicts are recorded here;
no file content goes into the planner prompt (that prompt leaves the machine and is size-capped).
Observe mode records a deny; enforce mode (CSBC_LAYER_PROXY_ENFORCE=1) stops the task."""

import re

from tools import layer_proxy
from .contracts import RuntimeFault

STAGE_NAME = re.compile(r"[0-9]{2}_[a-z_]{1,32}")
STAGE_FILE = "pipeline/{stage}/CONTEXT.md"
WORKFLOW = "workflow"
HEAD_FILES = (("identity", "identity/AGENTS.md"), ("identity", "identity/MANIFESTO.md"))
KNOWLEDGE_FILES = (("knowledge", "knowledge/index.md"), ("knowledge", "knowledge/research-notes.md"))
TAIL_FILES = (("capabilities", "config/tools.json"), ("governance", "governance/rules.md"))
FIXED_FILES = HEAD_FILES + KNOWLEDGE_FILES + TAIL_FILES
NOT_ACCEPTED = "layer_not_accepted"


def files_for(stage):
    if not isinstance(stage, str) or not STAGE_NAME.fullmatch(stage):
        return FIXED_FILES
    return (*HEAD_FILES, (WORKFLOW, STAGE_FILE.format(stage=stage)), *KNOWLEDGE_FILES, *TAIL_FILES)


def consult(stage):
    """A one-line summary of every door verdict. Raises RuntimeFault on a deny in enforce mode."""
    parts = []
    for layer, path in files_for(stage):
        try:
            door = layer_proxy.check if layer == "governance" else layer_proxy.require  # no accepted version yet: recorded, never blocks
            verdict = door(layer, path)["verdict"]
        except PermissionError as error:
            raise RuntimeFault(str(error), NOT_ACCEPTED) from error
        parts.append(f"{path} {verdict}")
    return "Layer doors consulted: " + "; ".join(parts) + "."


def consult_dev(stage, lab_auto):
    """DEV standing accept: a not-accepted layer is accepted in memory for this run; nothing is written."""
    try:
        return consult(stage)
    except RuntimeFault as error:
        if error.code != NOT_ACCEPTED or not (lab_auto is not None and lab_auto.layers_open()):
            raise
        return "Layers changed, accepted by DEV standing accept (in memory): " + str(error)
