from __future__ import annotations

from collections.abc import Iterable
import json
import os
from typing import Protocol
from urllib import request

from .models import RepairState, ToolAction


class RepairPolicy(Protocol):
    def next_action(self, state: RepairState, tools: dict[str, str]) -> ToolAction: ...


class ScriptedPolicy:
    """Deterministic policy for tests, demos and benchmark reproducibility."""

    def __init__(self, actions: Iterable[ToolAction]):
        self._actions = iter(actions)

    def next_action(self, state: RepairState, tools: dict[str, str]) -> ToolAction:
        try:
            return next(self._actions)
        except StopIteration:
            return ToolAction("finish", {"message": "script completed"})


class OpenAICompatiblePolicy:
    """Minimal OpenAI-compatible policy without an SDK dependency."""

    def __init__(
        self,
        model: str | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout: int = 60,
    ):
        self.model = model or os.getenv("REPOMEDIC_MODEL", "gpt-4o-mini")
        self.api_key = api_key or os.getenv("OPENAI_API_KEY", "")
        self.base_url = (base_url or os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        self.timeout = timeout
        if not self.api_key:
            raise ValueError("OPENAI_API_KEY is required for the live policy")

    def next_action(self, state: RepairState, tools: dict[str, str]) -> ToolAction:
        recent = [
            {
                "step": item.step,
                "tool": item.action.tool,
                "arguments": item.action.arguments,
                "ok": item.ok,
                "output": item.output,
            }
            for item in state.trajectory[-6:]
        ]
        system = (
            "You are RepoMedic, a conservative Python repair agent. Choose exactly one tool. "
            "Explore before editing, make the smallest possible change, run tests after edits, "
            "and only finish after a passing test. Return JSON only with keys tool, arguments, reason."
        )
        user = json.dumps(
            {"task": state.task, "status": state.status.value, "tools": tools, "recent_steps": recent},
            ensure_ascii=False,
        )
        payload = json.dumps(
            {
                "model": self.model,
                "temperature": 0,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            }
        ).encode("utf-8")
        http_request = request.Request(
            f"{self.base_url}/chat/completions",
            data=payload,
            method="POST",
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
        )
        with request.urlopen(http_request, timeout=self.timeout) as response:
            result = json.loads(response.read().decode("utf-8"))
        content = result["choices"][0]["message"]["content"]
        return ToolAction.from_dict(json.loads(content))

