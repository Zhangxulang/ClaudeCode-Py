# Claude Code Agent — CLI 命令手册

## 概述

CLI 入口：`claude-code-agent`

基于 `typer` 构建，安装后通过项目根目录下的命令即可调用。

---

## 全局选项

以下选项在任何子命令前均可使用：

| 选项 | 缩写 | 说明 |
|---|---|---|
| `--verbose` | `-v` | 启用详细输出 |
| `--debug` | `-d` | 启用调试模式（比 `-v` 更详细） |
| `--help` | `-h` | 查看帮助 |

---

## 1️⃣ `run` — 运行 Agent

**功能**：用指定的 LLM 模型执行一次代码分析/编辑任务。

### 基本用法

```bash
# 使用 .env 配置（默认读取 CLAUDE_PROVIDER / CLAUDE_MODEL / CLAUDE_API_KEY）
claude-code-agent run "你的提示词"

# 显示详细日志
claude-code-agent run "分析代码" -v

# 保存结果到文件
claude-code-agent run "检查安全漏洞" --output result.txt

# 详细输出 + 保存文件
claude-code-agent run "重构这个函数" -v --output refactor.txt
```

### 指定 Provider 和 Model

```bash
# DeepSeek
claude-code-agent run "用 Python 写一个快速排序" --provider deepseek --model deepseek-chat

# 智谱 GLM
claude-code-agent run "总结这段代码的功能" --provider zhipu --model glm-4-flash

# OpenAI
claude-code-agent run "解释这段代码" --provider openai --model gpt-4o

# Anthropic Claude
claude-code-agent run "帮我优化性能" --provider anthropic --model claude-sonnet-4-5-20251001

# Ollama（本地）
claude-code-agent run "分析代码" --provider ollama --model llama3:8b
```

### 完整参数列表

| 参数 | 缩写 | 默认值 | 说明 |
|---|---|---|---|
| `PROMPT` | — | **必填** | 要执行的任务提示词 |
| `--provider` | | 从 `.env` 读取 | LLM 提供商：`anthropic` / `openai` / `deepseek` / `zhipu` / `ollama` |
| `--model` | | 从 `.env` 读取 | 模型名称 |
| `--max-iterations` | | 10 | Agent 最大迭代步数 |
| `--timeout` | | 120 | 请求超时时间（秒） |
| `--interactive` | `-i` | false | 交互式模式（目前为占位功能） |
| `--output` | | 无 | 将结果保存到指定文件路径 |
| `--verbose` | `-v` | false | 详细输出 |
| `--debug` | `-d` | false | 调试模式 |

### 参数优先级

命令行参数 > 环境变量 (.env) > 代码默认值

示例：如果 `.env` 中设了 `CLAUDE_PROVIDER=deepseek`，但运行命令时传了 `--provider zhipu`，则最终使用 `zhipu`。

### 注意事项

- API Key 必须与 provider 匹配。例如使用 zhipu 时，`CLAUDE_API_KEY` 必须是智谱平台的 API Key。
- DeepSeek 需要在 [platform.deepseek.com](https://platform.deepseek.com/) 申请 API Key。
- Ollama 无需 API Key，但需要在本地启动 Ollama 服务（默认 `http://127.0.0.1:11434`）。

---

## 2️⃣ `new_session` — 创建新会话

**功能**：创建一个新的会话记录，用于追踪对话历史和工具调用。

```bash
# 创建自动生成 ID 的会话
claude-code-agent new_session

# 指定自定义会话 ID
claude-code-agent new_session --session my-session-id

# 详细输出
claude-code-agent new_session -v
```

输出示例：

```
✅ New session created: a1b2c3d4-e5f6-7890-abcd-ef1234567890
   Duration: 0.00s
   Messages: 0
   Tool calls: 0
```

---

## 3️⃣ `list_sessions` — 列出所有会话

**功能**：查看所有已创建的会话列表和统计信息。

```bash
# 列出所有会话
claude-code-agent list_sessions

# 显示详细信息
claude-code-agent list_sessions -v
```

输出示例（表格形式）：

```
┌──────────────────────────────────────┬──────────┬──────────┬───────────┐
│ Session ID                           │ Duration │ Messages │ Tool Calls │
├──────────────────────────────────────┼──────────┼──────────┼───────────┤
│ a1b2c3d4-e5f6-7890-abcd-ef1234567890 │ 120.50s  │ 15       │ 8          │
│ b2c3d4e5-f6a7-8901-bcde-fa1234567890 │ 45.20s   │ 6        │ 3          │
└──────────────────────────────────────┴──────────┴──────────┴───────────┘
```

---

## 4️⃣ `show_memory` — 查看会话记忆

**功能**：查看全局记忆摘要或指定会话的详细记忆内容。

```bash
# 查看全局记忆摘要
claude-code-agent show_memory

# 查看特定会话的记忆
claude-code-agent show_memory --session a1b2c3d4-e5f6-7890-abcd-ef1234567890

# 详细输出
claude-code-agent show_memory -v
```

---

## 5️⃣ `config` — 配置管理

**功能**：查看或管理当前配置。

```bash
# 查看当前配置
claude-code-agent config --show

# 查看指定配置文件
claude-code-agent config --path ./config.yaml

# 查看 .env 文件
claude-code-agent config --path .env
```

---

## 6️⃣ `version` — 版本信息

**功能**：显示当前工具的版本号。

```bash
claude-code-agent version
```

输出示例：

```
Claude Code Agent v1.0.0
```

---

## 快速参考

| 想做什么 | 命令 |
|---|---|
| 运行一次任务（用默认配置） | `claude-code-agent run "提示词"` |
| 用 DeepSeek 运行 | `claude-code-agent run "提示词" --provider deepseek --model deepseek-chat` |
| 用智谱 GLM 运行 | `claude-code-agent run "提示词" --provider zhipu --model glm-4-flash` |
| 运行并保存结果 | `claude-code-agent run "提示词" --output result.md` |
| 创建新会话 | `claude-code-agent new_session` |
| 列出所有会话 | `claude-code-agent list_sessions` |
| 查看版本 | `claude-code-agent version` |
| 查看帮助 | `claude-code-agent --help` |

---

## 常见问题

### Q：提示 `Connection refused` 错误？

可能是 Ollama 服务未启动。确保先运行 `ollama serve`。

### Q：提示 `401 Authentication Error`？

- 确认 `.env` 中的 `CLAUDE_API_KEY` 与选择的 provider 匹配。
- DeepSeek 的 key 以 `sk-` 开头。
- Zhipu 的 key 格式为 `xxx.xxx`。

### Q：提示 `ModuleNotFoundError`？

确保已安装依赖：

```bash
pip install -e ".[all]"
```
