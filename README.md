# RepoMedic Code Agent

一个面向 Python 项目的代码修复 Agent。它可以读取仓库、搜索代码、修改文件并运行 Pytest，完成“定位问题—生成修复—测试验证”的闭环。

## 功能

- 浏览、读取和搜索仓库代码
- 使用精确文本替换生成小范围补丁
- 修改后自动运行 Pytest
- 测试未通过时拒绝结束任务
- 限制访问路径、执行时间和输出长度
- 保存完整的 JSON 执行轨迹
- 支持脚本策略和 OpenAI 兼容模型

## 安装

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

## 使用

运行测试：

```bash
pytest
```

运行内置 Benchmark：

```bash
repomedic benchmark --output benchmark_results.json
```

接入 OpenAI 兼容模型：

```powershell
$env:OPENAI_API_KEY="your-key"
$env:OPENAI_BASE_URL="https://api.openai.com/v1"
$env:REPOMEDIC_MODEL="your-model"

repomedic repair --repo ./your-python-project --task "修复当前测试失败" --live
```

Agent 只开放以下工具：

| 工具 | 作用 |
| --- | --- |
| `list_files` | 查看仓库文件 |
| `read_file` | 读取文件内容 |
| `search_code` | 搜索代码引用 |
| `replace_text` | 精确替换代码 |
| `run_tests` | 运行 Pytest |

执行轨迹默认保存在 `.repomedic/trajectory.json`。

## 项目结构

```text
src/repomedic/
├── agent.py       # Agent 循环与状态管理
├── tools.py       # 代码工具
├── policies.py    # 模型与脚本策略
├── security.py    # 路径和执行限制
├── benchmark.py   # 内置修复任务
└── cli.py         # 命令行入口
```

## 测试结果

- 单元测试：6/6 通过
- 内置 Benchmark：5/5 通过
- 平均修复步骤：5.0

Benchmark 使用确定性脚本验证 Agent 的执行流程，不代表真实模型在未知 Bug 上的成功率。

## 限制

- 目前只支持 Python/Pytest 项目
- 使用工作区路径限制，不是操作系统级沙箱
- 代码修改采用精确文本替换，暂不支持通用 Diff

## License

[MIT](LICENSE)
