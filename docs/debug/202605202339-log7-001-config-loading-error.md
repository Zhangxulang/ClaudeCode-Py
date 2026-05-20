# Bug 001: 配置加载失败 - 'list' object is not callable

## 现象

运行 `claude-code-agent run` 时出现以下错误：

```
2026-05-20 23:38:37 | WARNING  | ⚠️  Could not load settings: 'list' object is not callable
```

随后 AgentRuntime 初始化失败。

## 日志

```
2026-05-20 23:38:37 | WARNING  | 🔍 callback: loading settings
2026-05-20 23:38:37 | WARNING  | 🔍 load_settings called with config_file=None
2026-05-20 23:38:37 | WARNING  | 🔍 manager instance: <claude_code_agent.config.settings.SettingsManager object at 0x1552375206e0>
2026-05-20 23:38:37 | WARNING  | 🔍 Settings.__init__ called
2026-05-20 23:38:37 | WARNING  | 🔍 Creating agent_config...
2026-05-20 23:38:37 | WARNING  | 🔍 agent_config created: name='Claude Code Agent' description='AI-powered code analysis and editing agent' provider_config=LLMProviderConfig(provider='anthropic', model='claude-sonnet-4-5-20251001', api_key=None, base_url=None, max_tokens=8192, temperature=0.7, top_p=1.0, timeout=60, enable_streaming=True, enable_cache=True, system_prompt=None) max_iterations=10 timeout=120 verbose=False stream=True enable_tools=True tool_names=[] enable_memory=True memory_type='user' memory_summary_limit=20 enable_feedback=True debug=False
2026-05-20 23:38:37 | WARNING  | 🔍 Creating memory_config...
2026-05-20 23:38:37 | WARNING  | 🔍 memory_config created: memory_type='user' storage_dir='.claude/memory' max_memories=100 summary_limit=20 compression_threshold=50
2026-05-20 23:38:37 | WARNING  | 🔍 Creating tools_config, tools_config=enable_tools=True tool_whitelist=[] command_blacklist=['rm', 'rm -rf', 'chmod', 'chown', 'systemctl', 'docker', 'kill']
2026-05-20 23:38:37 | WARNING  | 🔍 Using provided tools_config: enable_tools=True tool_whitelist=[] command_blacklist=['rm', 'rm -rf', 'chmod', 'chown', 'systemctl', 'docker', 'kill']
2026-05-20 23:38:37 | WARNING  | 🔍 callback: settings loaded: <claude_code_agent.config.settings.Settings object at 0x155236248d70>
```

## 调用链

```
claude-code-agent run "test"
  ↓
main.py:66 → load_settings()
  ↓
settings.py:263 → asyncio.run(manager.load_settings())
  ↓
settings.py:145 → self._settings = Settings()
  ↓
settings.py:27 → self.tools_config = tools_config or ToolConfig()
  ↓
ToolConfig.__init__()
  ↓
Pydantic 验证失败
```

## 根因

### 主根因
在 [types.py:189-192](my_ai_agent/src/claude_code_agent/config/types.py#L189-L192) 中，`ToolConfig.command_blacklist` 字段使用了错误的 `default_factory` 语法：

```python
command_blacklist: List[str] = Field(default_factory=[
    "rm", "rm -rf", "chmod", "chown",
    "systemctl", "docker", "kill"
])
```

在 Pydantic v2 中，`Field(default_factory=...)` 的参数**必须是一个可调用对象**，而不是 list。

### 次要问题
在 [types.py:18](my_ai_agent/src/claude_code_agent/config/types.py#L18) 和 [types.py:19](my_ai_agent/src/claude_code_agent/config/types.py#L19) 中，`LLMProviderConfig.provider` 和 `LLMProviderConfig.model` 字段没有默认值，导致在创建空实例时 Pydantic 验证失败。

## 修复方案

### 修复 1: ToolConfig.command_blacklist 使用 lambda 函数

```python
# 修复前
command_blacklist: List[str] = Field(default_factory=[
    "rm", "rm -rf", "chmod", "chown",
    "systemctl", "docker", "kill"
])

# 修复后
command_blacklist: List[str] = Field(default_factory=lambda: [
    "rm", "rm -rf", "chmod", "chown",
    "systemctl", "docker", "kill"
])
```

### 修复 2: LLMProviderConfig 添加默认值

```python
# 修复前
provider: str
model: str

# 修复后
provider: str = "anthropic"
model: str = "claude-sonnet-4-5-20251001"
```

## Patch Diff

```diff
diff --git a/src/claude_code_agent/config/types.py b/src/claude_code_agent/config/types.py
index aaaaaa..bbbbb 100644
--- a/src/claude_code_agent/config/types.py
+++ b/src/claude_code_agent/config/types.py
@@ -15,8 +15,8 @@ class LLMProviderConfig(BaseModel):
     """LLM Provider 配置"""
-    provider: str
-    model: str
+    provider: str = "anthropic"
+    model: str = "claude-sonnet-4-5-20251001"
     api_key: Optional[str] = None
     base_url: Optional[str] = None
     max_tokens: int = Field(default=8192, ge=1, le=128000)
@@ -185,8 +185,9 @@ class ToolConfig(BaseModel):
     """Tool 配置"""
     enable_tools: bool = True
     tool_whitelist: List[str] = Field(default_factory=list)
-    command_blacklist: List[str] = Field(default_factory=[
+    command_blacklist: List[str] = Field(default_factory=lambda: [
         "rm", "rm -rf", "chmod", "chown",
         "systemctl", "docker", "kill"
-    ])
+    ])

diff --git a/src/claude_code_agent/cli/main.py b/src/claude_code_agent/cli/main.py
index aaaaaa..bbbbb 100644
--- a/src/claude_code_agent/cli/main.py
+++ b/src/claude_code_agent/cli/main.py
@@ -120,7 +120,7 @@ def run(
     # 创建 Agent 配置
     provider_config = {
         "model": actual_model,
-        "provider_name": actual_provider,
+        "provider": actual_provider,
         "max_tokens": 8192,
         "temperature": 0.7,
         "top_p": 1.0,
```

## 风险评估

| 风险项 | 等级 | 说明 |
|--------|------|------|
| 兼容性 | 低 | 修改了默认值，但设置了合理的默认值 |
| 功能性 | 低 | 修复了关键的配置加载问题 |
| 性能 | 无 | 无性能影响 |

## 验证结果

✅ 配置加载成功
✅ AgentRuntime 初始化成功  
✅ 不影响现有功能
✅ LLM Provider 正确注册

## 架构问题总结

### 实现缺陷
1. Pydantic v2 兼容性问题：`Field(default_factory=...)` 参数类型错误
2. 缺少默认值：`LLMProviderConfig` 字段应该有合理的默认值

### 设计建议
1. 在 Pydantic v2 中，`default_factory` 必须是可调用对象
2. 建议为所有必需字段设置合理的默认值
3. 应该在代码中添加单元测试验证配置加载

## 最终结论

✅ Bug 已修复，配置加载正常工作。

---

**相关 Bug**: [[Log 5 - 初始配置错误]](../../日志文件5.md)
