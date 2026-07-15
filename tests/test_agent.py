from pathlib import Path

from repomedic.agent import RepairAgent
from repomedic.models import AgentStatus, ToolAction
from repomedic.policies import ScriptedPolicy


def _broken_repo(root: Path):
    (root / "calculator.py").write_text("def add(a, b):\n    return a - b\n", encoding="utf-8")
    (root / "test_calculator.py").write_text(
        "from calculator import add\n\ndef test_add():\n    assert add(2, 3) == 5\n", encoding="utf-8"
    )


def test_feedback_loop_repairs_and_verifies(tmp_path: Path):
    _broken_repo(tmp_path)
    policy = ScriptedPolicy(
        [
            ToolAction("run_tests"),
            ToolAction("read_file", {"path": "calculator.py"}),
            ToolAction(
                "replace_text",
                {"path": "calculator.py", "old_text": "return a - b", "new_text": "return a + b"},
            ),
            ToolAction("run_tests"),
            ToolAction("finish", {"message": "fixed"}),
        ]
    )
    state = RepairAgent(tmp_path, policy).run("fix add")
    assert state.status == AgentStatus.SUCCEEDED
    assert state.test_exit_code == 0
    assert state.changed_files == ["calculator.py"]


def test_finish_is_rejected_before_tests_pass(tmp_path: Path):
    _broken_repo(tmp_path)
    state = RepairAgent(
        tmp_path,
        ScriptedPolicy([ToolAction("finish"), ToolAction("finish")]),
        max_steps=2,
    ).run("pretend done")
    assert state.status == AgentStatus.FAILED
    assert "finish rejected" in state.trajectory[0].output

