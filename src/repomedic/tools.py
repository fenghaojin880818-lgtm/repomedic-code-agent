from __future__ import annotations

import subprocess
import sys
import time
from typing import Any

from .models import ToolAction
from .security import SafeWorkspace


class ToolRegistry:
    """Small, auditable tool surface. The model never supplies a shell command."""

    def __init__(self, workspace: SafeWorkspace, test_timeout: int = 30, output_limit: int = 8_000):
        self.workspace = workspace
        self.test_timeout = test_timeout
        self.output_limit = output_limit

    @property
    def descriptions(self) -> dict[str, str]:
        return {
            "list_files": "List repository files. arguments: pattern='*.py'",
            "read_file": "Read a UTF-8 file. arguments: path, start_line?, end_line?",
            "search_code": "Search text in repository. arguments: query, pattern?",
            "run_tests": "Run the fixed command: python -m pytest -q. No command argument accepted.",
            "replace_text": "Replace one exact occurrence. arguments: path, old_text, new_text",
            "finish": "Finish only after tests pass. arguments: message",
        }

    def execute(self, action: ToolAction) -> tuple[bool, str, int, int | None]:
        started = time.perf_counter()
        test_exit_code: int | None = None
        try:
            args = action.arguments
            if action.tool == "list_files":
                output = "\n".join(self.workspace.list_files(str(args.get("pattern", "*.py"))))
            elif action.tool == "read_file":
                output = self.workspace.read_text(
                    str(args["path"]), int(args.get("start_line", 1)), args.get("end_line")
                )
            elif action.tool == "search_code":
                output = "\n".join(
                    self.workspace.search(str(args["query"]), str(args.get("pattern", "*.py")))
                )
            elif action.tool == "run_tests":
                completed = subprocess.run(
                    [sys.executable, "-m", "pytest", "-q"],
                    cwd=self.workspace.root,
                    capture_output=True,
                    text=True,
                    timeout=self.test_timeout,
                    env=self.workspace.safe_environment(),
                    check=False,
                )
                test_exit_code = completed.returncode
                output = (completed.stdout + "\n" + completed.stderr).strip()
            elif action.tool == "replace_text":
                output = "changed: " + self.workspace.replace_text(
                    str(args["path"]), str(args["old_text"]), str(args["new_text"])
                )
            elif action.tool == "finish":
                output = str(args.get("message", "finished"))
            else:
                raise ValueError(f"Unknown tool: {action.tool}")
            ok = test_exit_code in (None, 0)
        except subprocess.TimeoutExpired:
            ok, output, test_exit_code = False, f"Tests timed out after {self.test_timeout}s", 124
        except (KeyError, ValueError, OSError, RuntimeError) as exc:
            ok, output = False, f"{type(exc).__name__}: {exc}"
        duration_ms = int((time.perf_counter() - started) * 1000)
        return ok, output[-self.output_limit :], duration_ms, test_exit_code

