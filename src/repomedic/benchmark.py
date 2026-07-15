from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import tempfile
import time

from .agent import RepairAgent
from .models import AgentStatus, ToolAction
from .policies import ScriptedPolicy


@dataclass(frozen=True)
class BenchmarkCase:
    name: str
    task: str
    module: str
    source: str
    test_source: str
    old_text: str
    new_text: str


CASES = [
    BenchmarkCase(
        "wrong_operator",
        "修复add函数，使加法测试通过",
        "calculator.py",
        "def add(a, b):\n    return a - b\n",
        "from calculator import add\n\ndef test_add():\n    assert add(2, 3) == 5\n",
        "return a - b",
        "return a + b",
    ),
    BenchmarkCase(
        "wrong_normalization",
        "用户名应统一转换成小写",
        "users.py",
        "def normalize(name):\n    return name.strip().upper()\n",
        "from users import normalize\n\ndef test_normalize():\n    assert normalize(' Alice ') == 'alice'\n",
        "return name.strip().upper()",
        "return name.strip().lower()",
    ),
    BenchmarkCase(
        "discount_formula",
        "修复折扣计算公式",
        "pricing.py",
        "def discounted(price, rate):\n    return price * (1 + rate)\n",
        "from pricing import discounted\n\ndef test_discount():\n    assert discounted(100, 0.2) == 80\n",
        "return price * (1 + rate)",
        "return price * (1 - rate)",
    ),
    BenchmarkCase(
        "missing_default",
        "缺少discount字段时使用0",
        "orders.py",
        "def total(order):\n    return order['price'] * (1 - order['discount'])\n",
        "from orders import total\n\ndef test_missing_discount():\n    assert total({'price': 50}) == 50\n",
        "order['discount']",
        "order.get('discount', 0)",
    ),
    BenchmarkCase(
        "boundary_clamp",
        "将百分比限制在0到100之间",
        "metrics.py",
        "def clamp_percent(value):\n    return max(value, 100)\n",
        "from metrics import clamp_percent\n\ndef test_bounds():\n    assert clamp_percent(-1) == 0\n    assert clamp_percent(50) == 50\n    assert clamp_percent(120) == 100\n",
        "return max(value, 100)",
        "return min(max(value, 0), 100)",
    ),
]


def _actions(case: BenchmarkCase) -> list[ToolAction]:
    return [
        ToolAction("run_tests", reason="establish failing baseline"),
        ToolAction("read_file", {"path": case.module}, "inspect relevant implementation"),
        ToolAction(
            "replace_text",
            {"path": case.module, "old_text": case.old_text, "new_text": case.new_text},
            "apply minimal patch",
        ),
        ToolAction("run_tests", reason="verify patch"),
        ToolAction("finish", {"message": "tests pass"}, "verified completion"),
    ]


def run_benchmark(output_path: str | Path | None = None) -> dict:
    results = []
    started = time.perf_counter()
    for case in CASES:
        with tempfile.TemporaryDirectory(prefix="repomedic-bench-") as directory:
            root = Path(directory)
            (root / case.module).write_text(case.source, encoding="utf-8")
            (root / f"test_{case.module}").write_text(case.test_source, encoding="utf-8")
            agent = RepairAgent(root, ScriptedPolicy(_actions(case)), max_steps=8)
            state = agent.run(case.task)
            results.append(
                {
                    "case": case.name,
                    "success": state.status == AgentStatus.SUCCEEDED,
                    "steps": state.step,
                    "changed_files": state.changed_files,
                    "test_exit_code": state.test_exit_code,
                    "unrelated_changes": [path for path in state.changed_files if path != case.module],
                }
            )
    elapsed = time.perf_counter() - started
    total = len(results)
    summary = {
        "total": total,
        "solved": sum(item["success"] for item in results),
        "solve_rate": sum(item["success"] for item in results) / total,
        "average_steps": sum(item["steps"] for item in results) / total,
        "unrelated_change_rate": sum(bool(item["unrelated_changes"]) for item in results) / total,
        "elapsed_seconds": round(elapsed, 3),
        "results": results,
    }
    if output_path:
        Path(output_path).write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary

