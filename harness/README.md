# Harness v3

为 Claude Code 和 Codex 提供共享的项目指令、工程复盘与独立审核。适用于本地 CLI，依赖 Python 3.8+ 标准库。

## 快速开始

下载仓库并解压，在 install.py 所在目录运行。建议先预览将要修改的文件。

| 操作 | macOS / Linux | Windows |
| --- | --- | --- |
| 预览 | `python3 install.py --dry-run` | `py -3 install.py --dry-run` |
| 安装 | `python3 install.py` | `py -3 install.py` |
| 检查文件 | `python3 install.py --check` | `py -3 install.py --check` |

重新打开客户端，检查并信任指向个人目录下 `.harness/v3.py hook` 的 UserPromptSubmit 和 Stop 两个 Hook。在目标项目根目录任选一个客户端执行一次初始化，然后检查项目变更并开启新会话。

- Claude Code 使用 `/harness init`
- Codex 使用 `$harness init`

同一用户在同一目录下的两个客户端共享登记。移动目录、使用独立 worktree 或更换机器后需重新登记。

## 日常使用

| 模式 | 适用场景 |
| --- | --- |
| audit | 只读体检，默认模式 |
| advise | 讨论方案、挑战假设、比较代价 |
| init | 登记当前项目，接入日常复盘与验证 |
| work | 实现功能、修复错误并验证 |
| review | 只读审核，寻找反例 |
| learn | 复盘具体事件，改进防护 |

例如 `/harness advise 离线同步需要每五秒轮询吗？` 或 `$harness review 检查重试会不会重复保存`。

## 自动复盘如何工作

登记后，Hook 比较一轮任务前后的文件元数据摘要。检测到变化时，请求模型继续一次，自查根因、漏测和可复用的改进。只有有价值的经验才写入项目 LESSONS.md。每触发十次会额外提示抽查近期工程问题。

模型可能漏掉问题，触发器也可能误判。目录扫描与模型续跑会增加耗时和使用量。安装器不会自动授予 Hook 信任。高风险变更仍需人工判断。

## 升级与回退

安装器合并已有指令和 Hook，备份到 `~/.harness/backups/`。支持从未修改的 v1、v2 升级。遇到冲突时保留定制内容并停止。详细的路径、限制与回退步骤见[使用说明](使用说明.txt)。

[查看 Skill](harness/SKILL.md) · [查看安装器与 Hook 源码](install.py)
