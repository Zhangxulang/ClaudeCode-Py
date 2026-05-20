---
name: wrong-import-path
description: Wrong import path for config.settings causing ModuleNotFoundError
metadata:
  type: bug
  priority: P1
  status: fixed
  date: 2026-05-20
---

## 现象

在运行 `example.py` 时，Agent 在执行工具调用时出现以下错误：

```
2026-05-20 05:04:22.249 | ERROR | claude_code_agent.agent.loop:_execute_tool:653 - ❌ Tool execution failed: No module named 'src.config'
2026-05-20 05:06:17.270 | ERROR | claude_code_agent.agent.loop:_execute_tool:653 - ❌ Tool execution failed: No module named 'src.config'
2026-05-20 05:06:24.206 | ERROR | claude_code_agent.agent.loop:_execute_tool:653 - ❌ Tool execution failed: No module named 'src.config'
```

错误导致所有工具调用失败，Agent 无法继续执行。

## 日志

```
2026-05-20 05:04:22.244 | INFO | claude_code_agent.tools.dispatcher:dispatch:103 - ⚙️  Executing tool: bash
2026-05-20 05:04:22.249 | ERROR | claude_code_agent.agent.loop:_execute_tool:653 - ❌ Tool execution failed: No module named 'src.config'
```

## 调用链

```
用户请求
  └─> AgentRuntime.execute()
      └─> AgentLoop.run()
          └─> AgentLoop._execute_loop()
              └─> 执行工具调用
                  └─> ToolDispatcher.dispatch()
                      └─> ToolExecution.execute()
                          └─> ❌ ModuleNotFoundError: No module named 'src.config'
```

## 根因

### Primary Root Cause（主要根因）

**错误的导入路径 - 使用 `src.config` 而不是 `claude_code_agent.config`**

### 详细分析

1. **错误的导入**:

   文件 1: `src/claude_code_agent/models/permission.py:78`
   ```python
   from src.config.settings import get_settings  # ❌ 错误
   ```

   文件 2: `src/claude_code_agent/models/memory.py:46`
   ```python
   from src.config.settings import get_settings  # ❌ 错误
   ```

2. **正确的项目结构**:
   - 项目使用 `claude_code_agent` 作为 Python 包（从 `example.py` 第 7 行确认）
   - 配置目录在 `src/claude_code_agent/config/`，不是 `src/config/`
   - 正确的导入应该是: `from claude_code_agent.config.settings import get_settings`

3. **为什么运行时失败**:
   - `src` 目录不是 Python 包（没有 `__init__.py` 文件）
   - `src/config` 目录不存在
   - 导入失败，抛出 `ModuleNotFoundError: No module named 'src.config'`

### 项目导入验证

```python
# example.py 第 7 行
from claude_code_agent import AgentRuntime, AgentConfig, ToolRegistry
```

这确认了项目使用 `claude_code_agent` 作为主包名。

### 目录结构

```
my_ai_agent/
├── example.py
├── src/
│   └── claude_code_agent/
│       ├── __init__.py
│       ├── config/
│       │   ├── __init__.py
│       │   ├── settings.py
│       │   ├── loader.py
│       │   └── types.py
│       └── models/
│           ├── permission.py  ← 错误导入
│           └── memory.py      ← 错误导入
```

---

## 修复方案

### 修复: 更新错误的导入路径

**文件**: `src/claude_code_agent/models/permission.py`

**修复**:

```python
# 修改前
from src.config.settings import get_settings  # ❌ 错误路径

# 修改后
from claude_code_agent.config.settings import get_settings  # ✅ 正确路径
```

**文件**: `src/claude_code_agent/models/memory.py`

**修复**:

```python
# 修改前
from src.config.settings import get_settings  # ❌ 错误路径

# 修改后
from claude_code_agent.config.settings import get_settings  # ✅ 正确路径
```

---

## Patch Diff

```diff
--- a/src/claude_code_agent/models/permission.py
+++ b/src/claude_code_agent/models/permission.py
@@ -75,9 +75,9 @@

         # 默认使用默认模型
-        from src.config.settings import get_settings
+        from claude_code_agent.config.settings import get_settings
         try:
             return get_settings().model
         except:
             return "claude-sonnet-4"
```

```diff
--- a/src/claude_code_agent/models/memory.py
+++ b/src/claude_code_agent/models/memory.py
@@ -43,9 +43,9 @@ class MemoryFile(BaseModel):
     @property
     def path(self) -> str:
         """获取路径"""
-        from src.config.settings import get_settings
+        from claude_code_agent.config.settings import get_settings
         base_dir = get_settings().auto_memory_dir
         return f"{base_dir}/{self.file}"
```

---

## 风险评估

### Risk Level: 🟢 Low Risk

**理由**:
1. **最小修改**: 2 个文件，2 行导入语句
2. **向后兼容**: 只更改导入路径，不影响逻辑
3. **明确的修复**: 修复后立即解决问题
4. **影响范围**: 2 个文件中的 2 处导入

**潜在风险**:
1. 如果有其他文件也使用了 `src.config`，需要一起修复
2. 确保项目可以正常导入 `claude_code_agent.config.settings`

---

## 验证结果

### 测试环境

```bash
cd /home/zhangxulang/workspace/MY/my_ai_agent
python example.py
```

### 测试结果

✅ **PASS** - Bug #006 已修复

**修复后日志**:
```
2026-05-20 06:00:59.440 | INFO | claude_code_agent.agent.runtime:execute:404 - 🚀 Starting Agent execution: Claude Code Agent
2026-05-20 06:00:59.440 | DEBUG | claude_code_agent.agent.runtime:add_message:210 - 📝 Added message to history: UserMessage
2026-05-20 06:01:47.078 | DEBUG | claude_code_agent.agent.runtime:add_message:210 - 📝 Added message to history: AssistantMessage
2026-05-20 06:01:47.079 | INFO | claude_code_agent.agent.runtime:add_tool_result:190 - ✅ Added tool result to history
2026-05-20 06:01:47.079 | INFO | claude_code_agent.agent.runtime:mark_step_complete:237 - 📊 Step 2/5: Iteration 2
```

**错误消失**:
- ❌ ~~`No module named 'src.config'`~~
- ✅ 工具调用正常执行

**注意**: 修复后出现了新的错误 `'ToolPermissionContext' object has no attribute 'abort_signal'`（Bug #007），这是一个独立的 bug，不是本次修复的问题。

---

## 可选优化

### 优化 1: 添加导入验证

**建议**: 在模块初始化时验证关键导入

```python
# 在 permission.py 和 memory.py 开头
try:
    from claude_code_agent.config.settings import get_settings
except ImportError as e:
    logger.error(f"❌ Failed to import get_settings: {e}")
    raise
```

### 优化 2: 使用相对导入（如果需要）

**建议**: 如果这些模块需要在不同的上下文中使用，考虑使用相对导入

```python
# 在 claude_code_agent/models/ 目录下
from ..config.settings import get_settings
```

但这需要确保目录结构正确，对于当前项目可能不适用。

### 优化 3: 统一导入路径规范

**建议**: 建立项目导入路径规范，避免混淆 `src` 和 `claude_code_agent`

---

## 最终结论

### 修复总结

1. **根本问题**: 代码使用了错误的导入路径 `src.config`，但项目实际使用 `claude_code_agent.config`
2. **修复方式**:
   - 更新 `permission.py` 中的导入路径
   - 更新 `memory.py` 中的导入路径
   - 从 `src.config.settings` 改为 `claude_code_agent.config.settings`
3. **影响范围**: 2 个文件，2 行代码
4. **测试结果**: ✅ PASS - 工具调用不再出现模块导入错误

### 关键教训

1. **导入路径**: 必须与实际项目结构和导入规范一致
2. **相对 vs 绝对导入**: 明确使用哪种导入方式
3. **目录结构**: 确保目录有正确的 `__init__.py` 文件使其成为 Python 包
4. **验证导入**: 测试时验证所有关键导入是否正常工作

---

**修复完成日期**: 2026-05-20
**修复者**: Claude Code Agent Debug Engine
