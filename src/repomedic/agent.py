from __future__ import annotations

import json
from pathlib import Path

from .models import AgentStatus, RepairState, StepRecord
from .policies import RepairPolicy
from .security import SafeWorkspace
from .tools import ToolRegistry


class RepairAgent:
    def __init__(
        self,
        repository: str | Path,
        policy: RepairPolicy,
        max_steps: int = 12,
        test_timeout: int = 30,
    ):
        self.workspace = SafeWorkspace(repository)
        self.policy = policy
        self.tools = ToolRegistry(self.workspace, test_timeout=test_timeout)
        self.max_steps = max_steps

    def run(self, task: str, trajectory_path: str | Path | None = None) -> RepairState:
        state = RepairState(task=task, max_steps=self.max_steps)
        for step in range(1, self.max_steps + 1):
            state.step = step
            try:
                action = self.policy.next_action(state, self.tools.descriptions)
            except Exception as exc:  # Provider/network errors become an auditable blocked state.
                state.status = AgentStatus.BLOCKED
                state.final_message = f"Policy failed: {type(exc).__name__}: {exc}"
                break

            if action.tool == "finish" and state.test_exit_code != 0:
                ok, output, duration_ms, test_code = (
                    False,
                    "finish rejected: tests have not passed",
                    0,
                    None,
                )
            else:
                ok, output, duration_ms, test_code = self.tools.execute(action)

            if test_code is not None:
                state.test_exit_code = test_code
            state.changed_files = self.workspace.changed_files()
            state.trajectory.append(StepRecord(step, action, output, ok, duration_ms))

            if action.tool in {"list_files", "read_file", "search_code"}:
                state.status = AgentStatus.EXPLORING
            elif action.tool == "replace_text":
                state.status = AgentStatus.PATCHING if ok else AgentStatus.FAILED
            elif action.tool == "run_tests":
                state.status = AgentStatus.TESTING
            elif action.tool == "finish" and ok:
                state.status = AgentStatus.SUCCEEDED
                state.final_message = output
                break

        else:
            state.status = AgentStatus.FAILED
            state.final_message = f"Reached max_steps={self.max_steps}"

        if trajectory_path:
            path = Path(trajectory_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(state.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        return state

