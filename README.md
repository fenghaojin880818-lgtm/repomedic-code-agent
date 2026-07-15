<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10%2B-blue" alt="Python" />
  <img src="https://img.shields.io/badge/Agent-Test--Driven-purple" alt="Agent" />
  <img src="https://img.shields.io/badge/Safety-Workspace%20Sandbox-orange" alt="Safety" />
  <img src="https://img.shields.io/badge/License-MIT-green" alt="License" />
</p>

# RepoMedic Code Agent

> 基于测试反馈驱动的Python代码修复Agent，支持代码探索、故障定位、最小补丁、自动测试、安全执行与轨迹评测。

## 项目背景

真实研发中存在大量“小而重复”的缺陷：运算符写错、字段缺失、边界条件错误、接口返回变化等。传统大模型可以给出建议，但无法确认修改是否真的解决问题，也可能修改无关文件或执行危险命令。

RepoMedic把修复过程设计为一个可审计闭环：

```text
任务分析 → 代码探索 → 运行测试 → 最小修改 → 回归测试 → 验证完成
```

项目重点不是生成更多代码，而是让Agent的每一步都受到工具边界、状态机和测试结果约束。

## 核心架构

```mermaid
flowchart LR
    A[Issue/报错信息] --> B[Repair Policy]
    B --> C{选择一个工具}
    C --> D[list_files]
    C --> E[read_file]
    C --> F[search_code]
    C --> G[replace_text]
    C --> H[run_tests]
    D --> I[Tool Observation]
    E --> I
    F --> I
    G --> I
    H --> I
    I --> J[Repair State]
    J --> B
    J --> K{测试是否通过}
    K -->|否| B
    K -->|是| L[finish + 轨迹报告]
```

### 1. 测试反馈状态机

Agent状态包括：

```text
ANALYZING → EXPLORING → PATCHING → TESTING → SUCCEEDED/FAILED/BLOCKED
```

- 修改后必须重新运行Pytest。
- 没有通过测试时，`finish`会被执行层拒绝。
- 达到最大步骤数后自动失败，避免无限循环。
- 模型/API异常进入`BLOCKED`，保留错误原因和已有轨迹。

### 2. 最小工具面

| 工具 | 用途 | 安全约束 |
|---|---|---|
| `list_files` | 查看代码文件 | 忽略`.git`、虚拟环境和缓存目录 |
| `read_file` | 按行读取文件 | 仓库边界、文件大小限制 |
| `search_code` | 搜索函数/字段引用 | 结果数量与文件类型限制 |
| `replace_text` | 精确替换代码 | `old_text`必须且只能匹配一次 |
| `run_tests` | 获取真实执行反馈 | 固定执行`python -m pytest -q`、超时、输出截断 |

模型不能提交任意Shell命令，降低命令注入和误删除风险。

### 3. 可插拔决策策略

- `ScriptedPolicy`：确定性动作序列，用于单元测试、Benchmark和Bug复现。
- `OpenAICompatiblePolicy`：调用OpenAI兼容的`/chat/completions`接口，根据最近轨迹选择下一工具。

Agent运行时与模型提供方解耦，便于对相同工具环境做模型对照实验。

### 4. 可审计轨迹

每一步记录：

- 工具名称和参数
- 选择原因
- 工具输出
- 成功/失败状态
- 执行耗时
- 修改文件列表
- 最终测试退出码

轨迹默认保存为`.repomedic/trajectory.json`，可用于Bad Case分析和后续评测。

## 快速开始

### 安装

```bash
git clone https://github.com/fenghaojin880818-lgtm/repomedic-code-agent.git
cd repomedic-code-agent
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS/Linux
source .venv/bin/activate

pip install -e ".[dev]"
```

### 运行自动化测试

```bash
pytest
```

### 运行内置Bug Benchmark

```bash
repomedic benchmark --output benchmark_results.json
```

当前内置5条可复现烟雾任务：

| Bug类型 | 示例 |
|---|---|
| 运算符错误 | 加法函数错误使用减法 |
| 规范化错误 | 用户名错误转成大写 |
| 业务公式错误 | 折扣公式加减号错误 |
| 字段缺失 | 缺少`discount`时触发`KeyError` |
| 边界条件 | 百分比没有限制在0～100 |

本地验证结果：

| 指标 | 结果 |
|---|---:|
| 测试用例 | 6/6通过 |
| Benchmark解决率 | 5/5（100%） |
| 平均修复步骤 | 5.0 |
| 无关文件修改率 | 0% |

> 以上是`ScriptedPolicy`确定性烟雾基准，用于验证执行闭环和安全约束，不代表真实LLM的修复成功率。接入真实模型后应另建至少30条盲测任务并单独报告结果。

## 接入真实模型

设置OpenAI兼容接口：

```bash
# PowerShell
$env:OPENAI_API_KEY="your-key"
$env:OPENAI_BASE_URL="https://api.openai.com/v1"
$env:REPOMEDIC_MODEL="your-model"

# Bash
export OPENAI_API_KEY="your-key"
export OPENAI_BASE_URL="https://api.openai.com/v1"
export REPOMEDIC_MODEL="your-model"
```

运行修复：

```bash
repomedic repair \
  --repo ./your-python-project \
  --task "修复订单缺少discount字段时的KeyError，并确保测试通过" \
  --live \
  --max-steps 12 \
  --timeout 30
```

也可以使用`--actions actions.json`加载确定性动作，复现某条失败轨迹；`--live`和`--actions`必须二选一。

仓库提供了[动作脚本示例](examples/actions.example.json)，便于理解模型与执行层之间的JSON协议。

## 项目结构

```text
repomedic-code-agent/
├── src/repomedic/
│   ├── agent.py          # 修复循环与状态转换
│   ├── benchmark.py      # 5条可复现Bug任务
│   ├── cli.py            # 命令行入口
│   ├── models.py         # Action、State和Trajectory模型
│   ├── policies.py       # Scripted与OpenAI兼容策略
│   ├── security.py       # 路径边界、文件限制与变更跟踪
│   └── tools.py          # 受控工具实现
├── tests/                # 安全、闭环和Benchmark测试
├── .github/workflows/    # 持续集成
├── pyproject.toml
└── README.md
```

## 关键Trade-off

### 为什么不允许模型直接执行Shell？

直接Shell最灵活，但命令注入、越权访问和误删除风险更高。当前版本选择固定Pytest命令和结构化文件工具，牺牲部分通用性，换取更清晰的权限边界和可测试性。

### 为什么使用精确文本替换，而不是任意Diff？

精确替换要求旧代码唯一匹配，能够避免补丁错误应用到多个相似位置；缺点是对格式变化敏感。后续可增加统一Diff解析，但仍应在应用前校验目标行和文件哈希。

### 为什么同时保留ScriptedPolicy？

如果所有测试都依赖在线模型，结果会受到模型升级、网络和随机性的影响。确定性策略用于验证Agent执行框架；真实模型评测负责衡量自主规划能力，两者不能混为一个指标。

## 当前限制与下一步

- 当前仅支持Python/Pytest项目。
- 文件隔离是工作区级限制，还不是Docker/操作系统级沙箱。
- `OpenAICompatiblePolicy`尚未在公开盲测集上报告指标。
- 下一步计划增加Docker临时容器、统一Diff、测试分层和30～50条真实Bug评测集。

## 简历描述参考

> 面向中小型Python仓库中重复性Bug定位和修复耗时的问题，设计“任务分析—代码探索—补丁生成—测试验证—失败重试”的自主修复闭环；实现文件读取、代码搜索、精确Patch和Pytest执行等受控工具，并通过仓库路径白名单、命令固定化、超时、输出截断及最大步骤限制降低Agent执行风险。构建可审计Trajectory与确定性Bug Benchmark，支持对工具调用、修改文件、测试结果和执行耗时进行量化分析。

## License

[MIT](LICENSE)
