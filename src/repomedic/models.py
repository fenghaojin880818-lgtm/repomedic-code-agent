from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class AgentStatus(str, Enum):
    ANALYZING = "analyzing"
    EXPLORING = "exploring"
    PATCHING = "patching"
    TESTING = "testing"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    BLOCKED = "blocked"


@dataclass(frozen=True)
class ToolAction:
    tool: str
    arguments: dict[str, Any] = field(default_factory=dict)
    reason: str = ""

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "ToolAction":
        return cls(
            tool=str(value.get("tool", "")),
            arguments=dict(value.get("arguments") or {}),
            reason=str(value.get("reason", "")),
        )


@dataclass
class StepRecord:
    step: int
    action: ToolAction
    output: str
    ok: bool
    duration_ms: int


@dataclass
class RepairState:
    task: str
    status: AgentStatus = AgentStatus.ANALYZING
    step: int = 0
    max_steps: int = 12
    changed_files: list[str] = field(default_factory=list)
    test_exit_code: int | None = None
    trajectory: list[StepRecord] = field(default_factory=list)
    final_message: str = ""

    def to_dict(self) -> dict[str, Any]:
        value = asdict(self)
        value["status"] = self.status.value
        return value

