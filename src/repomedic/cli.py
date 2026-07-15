from __future__ import annotations

import argparse
import json
from pathlib import Path

from .agent import RepairAgent
from .benchmark import run_benchmark
from .models import ToolAction
from .policies import OpenAICompatiblePolicy, ScriptedPolicy


def _load_actions(path: str) -> list[ToolAction]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return [ToolAction.from_dict(item) for item in data]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="repomedic", description="测试反馈驱动的Python代码修复Agent")
    subparsers = parser.add_subparsers(dest="command", required=True)

    repair = subparsers.add_parser("repair", help="运行一次代码修复")
    repair.add_argument("--repo", required=True, help="目标Python仓库")
    repair.add_argument("--task", required=True, help="Issue或修复目标")
    repair.add_argument("--actions", help="确定性JSON动作脚本，用于复现和调试")
    repair.add_argument("--live", action="store_true", help="使用OpenAI兼容模型策略")
    repair.add_argument("--model", help="模型名称，默认读取REPOMEDIC_MODEL")
    repair.add_argument("--base-url", help="OpenAI兼容API地址")
    repair.add_argument("--max-steps", type=int, default=12)
    repair.add_argument("--timeout", type=int, default=30)
    repair.add_argument("--trajectory", default=".repomedic/trajectory.json")

    benchmark = subparsers.add_parser("benchmark", help="运行内置可复现Bug基准")
    benchmark.add_argument("--output", default="benchmark_results.json")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if args.command == "benchmark":
        result = run_benchmark(args.output)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    if args.live == bool(args.actions):
        raise SystemExit("repair必须且只能选择 --live 或 --actions")
    policy = (
        OpenAICompatiblePolicy(model=args.model, base_url=args.base_url)
        if args.live
        else ScriptedPolicy(_load_actions(args.actions))
    )
    agent = RepairAgent(args.repo, policy, max_steps=args.max_steps, test_timeout=args.timeout)
    state = agent.run(args.task, args.trajectory)
    print(json.dumps(state.to_dict(), ensure_ascii=False, indent=2))
    raise SystemExit(0 if state.status.value == "succeeded" else 1)


if __name__ == "__main__":
    main()

