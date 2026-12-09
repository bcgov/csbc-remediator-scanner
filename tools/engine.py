"""reference assessment's bounded execution core. It does not choose workflow stages."""

from dataclasses import dataclass
from typing import Callable, Protocol, TypeVar


STAGES = frozenset({
    "launcher", "00_discover", "01_triage", "02_spec", "03_plan",
    "04_testdata", "05_patch", "06_recheck", "07_report",
})
CAPABILITIES = frozenset({
    "agentic.py", "tools/recon.sh", "tools/connect.sh", "tools/get-token.sh",
})
TARGET_CAPABILITIES = frozenset({"tools/connect.sh", "tools/get-token.sh"})
T = TypeVar("T")


class ExecutionBlocked(ValueError):
    """A required execution control did not allow the operation."""


class Recorder(Protocol):
    def append(self, data: dict) -> None: ...


@dataclass(frozen=True)
class Invocation:
    tool: str
    stage: str
    target_ref: str = "unrecorded"
    scope_ref: str = "unrecorded"
    assessment: dict | None = None
    limits: str = (
        "Metadata only. No action authorization, stage verification or owner acceptance."
    )


Hook = Callable[[Invocation], bool]


class Engine:
    def __init__(
        self, recorder: Recorder, *,
        before_hooks: tuple[Hook, ...] = (),
        after_hooks: tuple[Hook, ...] = (),
    ):
        if recorder is None:
            raise ExecutionBlocked("Execution requires a run record")
        self.recorder = recorder
        self.before_hooks = tuple(before_hooks)
        self.after_hooks = tuple(after_hooks)

    @staticmethod
    def validate(call: Invocation) -> None:
        if call.tool not in CAPABILITIES or call.stage not in STAGES:
            raise ExecutionBlocked("Unknown capability or stage")
        if call.tool in TARGET_CAPABILITIES:
            if call.stage == "launcher":
                raise ExecutionBlocked("Capability requires an explicit assessment stage")
            for value in (call.target_ref, call.scope_ref):
                if not value or value == "unrecorded":
                    raise ExecutionBlocked("Capability requires target and scope references")

    def _record(self, call: Invocation, status: str) -> None:
        event = {
            "kind": "lifecycle" if call.tool == "agentic.py" else "tool",
            "tool": call.tool, "stage": call.stage, "status": status,
            "target_ref": call.target_ref, "scope_ref": call.scope_ref,
            "owner_approval": {"status": "pending"},
            "summary": "Capability boundary reported this execution state.",
            "limits": call.limits,
        }
        if call.assessment is not None:
            event["assessment"] = call.assessment
        self.recorder.append(event)

    @staticmethod
    def _check_hooks(hooks: tuple[Hook, ...], call: Invocation) -> None:
        for hook in hooks:
            if hook(call) is not True:
                raise ExecutionBlocked("Execution hook did not explicitly allow continuation")

    def start(self, call: Invocation) -> None:
        """Check controls and persist entry before the caller can perform an action."""
        self.validate(call)
        self._check_hooks(self.before_hooks, call)
        self._record(call, "started")

    def execute(self, call: Invocation, action: Callable[[], T]) -> T:
        """Execute one code-owned callable. Never record its arguments or result."""
        self.start(call)
        status = "failed"
        try:
            result = action()
            self._check_hooks(self.after_hooks, call)
            status = "completed"
            return result
        finally:
            self._record(call, status)
