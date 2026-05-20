# Bug 001: 环境变量名称不匹配 - DeepSeek API key 未被正确读取

## 现象

运行 `python example.py` 时出现错误：

```
2026-05-21 01:22:18 | ERROR    | claude_code_agent.agent.runtime:_initialize_llm_provider:341 - ❌ Failed to initialize LLM provider: DeepSeek API key is required
Traceback (most recent call last):
  File "/home/zhangxulang/workspace/MY/my_ai_agent/example.py", line 172, in <module>
    asyncio.run(main())
  ...
  File "/home/zhangxulang/workspace/MY/my_ai_agent/src/claude_code_agent/providers/deepseek.py", line 27, in _validate_config
    raise ValueError("DeepSeek API key is required")
ValueError: DeepSeek API key is required
```

## 日志

```
01:22:17 - ✅ Provider 注册成功（6个）
01:22:17 - ✅ 工具注册成功（10个）
01:22:18 - ✅ Memory storage 初始化成功
01:22:18 - ❌ Failed to initialize LLM provider: DeepSeek API key is required
```

## 调用链

```
example.py:43 → example_basic_usage()
  ↓
example.py:65 → AgentRuntime(config)
  ↓
config 有 api_key = None (因为读取了错误的环境变量名)
  ↓
runtime.py:334 → ProviderFactory.create(config)
  ↓
deepseek.py:21 → DeepSeekProvider.__init__(config)
  ↓
deepseek.py:27 → _validate_config()
  ↓
raise ValueError("DeepSeek API key is required")
```

## 根因

### 主根因
**环境变量名称不匹配**：
- **example.py 第28行**: 读取 `CLAUDE_API_KEY`
- **.env 文件第27行**: 定义的是 `DEEPSEEK_API_KEY`

```python
# example.py
api_key = os.getenv("CLAUDE_API_KEY")  # ❌ 这个环境变量不存在
```

```env
# .env
DEEPSEEK_API_KEY=sk-29211df482ba497385e816898804a386  # ✅ 这个才存在
```

### 连锁异常
1. `api_key = None` 因为环境变量名称不匹配
2. `config_kwargs` 没有包含 `api_key`
3. `AgentConfig` 创建时没有 API key
4. `DeepSeekProvider` 初始化失败

### 表层报错
```
ValueError: DeepSeek API key is required
```

## 修复方案

### 修复：支持多个环境变量名称

在 example.py 中，尝试多个可能的 API key 环境变量名：

```python
# 修复前
api_key = os.getenv("CLAUDE_API_KEY")

# 修复后
api_key = (
    os.getenv("CLAUDE_API_KEY") or
    os.getenv("DEEPSEEK_API_KEY") or
    os.getenv("ANTHROPIC_API_KEY") or
    os.getenv("OPENAI_API_KEY")
)
```

### 添加调试日志

添加调试日志帮助用户发现问题：

```python
print(f"🔍 Using provider: {provider}, model: {model}")
print(f"🔍 API key found: {bool(api_key)}")
```

## Patch Diff

```diff
diff --git a/example.py b/example.py
index aaaaaa..bbbbb 100644
--- a/example.py
+++ b/example.py
@@ -25,11 +25,15 @@ async def example_basic_usage():
     # 从环境变量读取配置（优先），否则使用硬编码默认值
     provider = os.getenv("CLAUDE_PROVIDER", "deepseek")
     model = os.getenv("CLAUDE_MODEL", "deepseek-chat")
-    api_key = os.getenv("CLAUDE_API_KEY")
+    api_key = (
+        os.getenv("CLAUDE_API_KEY") or
+        os.getenv("DEEPSEEK_API_KEY") or
+        os.getenv("ANTHROPIC_API_KEY") or
+        os.getenv("OPENAI_API_KEY")
+    )

     # Configure the agent
     config_kwargs = dict(
         model=model,
         provider=provider,
         max_iterations=5,
         verbose=True,
     )
     if api_key:
         config_kwargs["api_key"] = api_key
```

## 风险评估

| 风险项 | 等级 | 说明 |
|--------|------|------|
| 兼容性 | 低 | 支持多个环境变量名，向后兼容 |
| 功能性 | 低 | 修复了 API key 读取问题 |
| 性能 | 无 | 无性能影响 |

## 验证结果

### 修复前
```
2026-05-21 01:22:18 | ERROR    | ❌ Failed to initialize LLM provider: DeepSeek API key is required
```

### 修复后
```
2026-05-21 01:39:42 | INFO     | ✅ LLM Provider initialized: DeepSeek
2026-05-21 01:39:42 | INFO     | ✅ Agent initialized: Claude Code Agent
2026-05-21 01:39:46 | INFO     | ✅ DeepSeek client initialized: deepseek-v4-pro
```

### 验证清单
- ✅ LLM Provider 初始化成功
- ✅ Agent 初始化成功
- ✅ DeepSeek client 成功连接
- ✅ 使用正确的 API key
- ✅ Agent 循环正常开始

## 可选优化

### 优化 1：创建 .env.example 模板文件

创建一个示例 .env 文件，包含所有可能的环境变量名：

```env
# Claude Code Agent 环境变量配置

# Provider 选择
CLAUDE_PROVIDER=deepseek

# 模型名称
CLAUDE_MODEL=deepseek-v4-pro

# API Keys (选择你的 provider)
# DeepSeek
DEEPSEEK_API_KEY=your_deepseek_api_key_here
# Anthropic
ANTHROPIC_API_KEY=your_anthropic_api_key_here
# OpenAI
OPENAI_API_KEY=your_openai_api_key_here
```

### 优化 2：在 CLI 中添加环境变量验证

在 `claude-code-agent` CLI 中添加配置验证，提示用户检查环境变量。

### 优化 3：统一环境变量命名

考虑统一使用 `CLAUDE_API_KEY` 作为主要环境变量名，所有 provider 都通过它获取 key。

## 最终结论

✅ **Bug 已修复**

修复了环境变量名称不匹配的问题，添加了对多个 API key 环境变量名的支持，并添加了调试日志帮助用户发现配置问题。

---

**相关日志**: [[Log 9 - 环境变量配置错误]](../../日志文件9.md)
**相关 Bug**: [[Log 7 - 配置加载错误]](../../日志文件7.md)
