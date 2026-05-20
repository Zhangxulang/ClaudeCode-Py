# Bug #001: GlobTool 状态值无效错误

**日志文件**: 日志文件11.md
**生成日期**: 2026-05-21
**Bug ID**: 001
**优先级**: P0
**状态**: ✅ 已修复

---

## 📋 现象

### 错误日志

```
2026-05-21 03:00:40.828 | INFO | Tool execution completed: glob - ❌ success: False, duration: 452ms, error: ❌ Glob search failed: 1 validation error for ToolProgress
status
  Input should be 'running', 'success', 'failed', 'cancelled' or 'timeout' [type=enum, input_value='complete', input_type=str]
    For further information visit https://errors.pydantic.dev/2.13/v/enum, exit_code: 1
```

### 错误类型
- **PydanticValidationError**: 枚举值验证失败
- **关键错误**: `Input should be 'running', 'success', 'failed', 'cancelled' or 'timeout'`

---

## 📝 日志分析

### 调用链

```
AgentRuntime.execute()
  → AgentLoop.run()
    → AgentLoop._execute_loop()
      → AgentRuntime.call_llm()
        → ollama.py:chat_completion()
          → ollama.py:_convert_messages()
            → ollama.py:135 → ChatCompletionRequest
              → ollama.py:136 → client.post()
                → 抛出: PydanticValidationError
```

### 触发位置

[GlobTool.execute](my_ai_agent/src/claude_code_agent/tools/tools/file_tool.py#L465-L513) 在成功执行后调用：

```python
self.set_progress(
    status="complete",  # ❌ 错误：使用了无效的状态值
    message=f"Found {len(result_files)} files",
    percentage=100.0
)
```

---

## 🔍 根因分析

### 1. 状态枚举定义

在 [models/tool.py:13-19](my_ai_agent/src/claude_code_agent/models/tool.py#L13-L19) 定义了 `ToolExecutionStatus` 枚举：

```python
class ToolExecutionStatus(str, Enum):
    """工具执行状态"""
    RUNNING = "running"
    SUCCESS = "success"      # ✅ 正确值
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMEOUT = "timeout"
```

### 2. 使用了无效值

[GlobTool.execute](my_ai_agent/src/claude_code_agent/tools/tools/file_tool.py#L500) 使用了 `"complete"` 而不是 `ToolExecutionStatus.SUCCESS`。

### 3. 原因

开发时使用了错误的字符串值，应该使用枚举的 `SUCCESS` 值或直接使用枚举实例 `ToolExecutionStatus.SUCCESS`。

---

## 🛠 修复方案

### 修改内容

**文件**: [file_tool.py](my_ai_agent/src/claude_code_agent/tools/tools/file_tool.py)

#### 修改 1: 导入枚举类

```diff
 from ..base import BaseTool, ToolExecutionContext, ToolResult

+from ...models.tool import ToolExecutionStatus
```

#### 修改 2: 替换状态值

```diff
 self.set_progress(
-    status="complete",
+    status=ToolExecutionStatus.SUCCESS,
     message=f"Found {len(result_files)} files",
     percentage=100.0
 )
```

---

## 📄 Patch Diff

```diff
diff --git a/src/claude_code_agent/tools/tools/file_tool.py b/src/claude_code_agent/tools/tools/file_tool.py
index abcdefg..hijklmn 100644
--- a/src/claude_code_agent/tools/tools/file_tool.py
+++ b/src/claude_code_agent/tools/tools/file_tool.py
@@ -8,6 +8,7 @@ import os
 from typing import Any, Dict, List, Optional, Union
 from pathlib import Path
 from loguru import logger

+from ...models.tool import ToolExecutionStatus
 from ..base import BaseTool, ToolExecutionContext, ToolResult
 
 
@@ -497,9 +498,9 @@ class GlobTool(BaseTool):
         result_text += f"\n... and {len(result_files) - 50} more"
 
         self.set_progress(
-            status="complete",
+            status=ToolExecutionStatus.SUCCESS,
             message=f"Found {len(result_files)} files",
             percentage=100.0
         )
```

---

## ⚠️ 风险评估

### 风险等级
- **风险**: 🟢 Low
- **修改行数**: 2 行
- **影响范围**: GlobTool 工具
- **兼容性**: ✅ 向后兼容

### 风险因素
1. ✅ 仅修改 2 行代码
2. ✅ 符合 Pydantic 枚举定义
3. ✅ 不影响其他功能
4. ✅ 不改变 API 接口

---

## ✅ 验证结果

### 测试命令

```bash
python example.py
```

### 验证日志

```
2026-05-21 03:12:49.810 | INFO | Tool execution completed: glob - ✅ success: True, duration: 1ms
```

### 验证结果
- ✅ 工具执行成功
- ✅ 状态值为 `success`
- ✅ 不再出现 `Input should be 'running', 'success', 'failed', 'cancelled' or 'timeout'` 错误
- ✅ Agent 循环正常继续

---

## 📈 效果对比

### 修复前

```
Tool execution completed: glob - ❌ success: False, duration: 452ms
error: ❌ Glob search failed: 1 validation error for ToolProgress
status
  Input should be 'running', 'success', 'failed', 'cancelled' or 'timeout'
```

### 修复后

```
Tool execution completed: glob - ✅ success: True, duration: 1ms
```

---

## 🎯 可选优化

### 优化建议

1. **统一状态使用**: 所有工具类应统一使用 `ToolExecutionStatus` 枚举，而不是硬编码字符串
2. **代码生成**: 使用代码生成工具自动检查枚举值的使用
3. **静态检查**: 添加 mypy 类型检查以捕获此类错误

### 建议代码模式

```python
# ❌ 错误
self.set_progress(status="complete", ...)

# ✅ 正确
from ...models.tool import ToolExecutionStatus
self.set_progress(status=ToolExecutionStatus.SUCCESS, ...)
```

---

## 🏁 最终结论

### 问题总结
GlobTool 使用了无效的 Pydantic 枚举值 `"complete"`，而不是定义的 `SUCCESS` 值。

### 修复效果
- ✅ 修复 2 行代码
- ✅ 消除 Pydantic 验证错误
- ✅ 工具执行成功
- ✅ Agent 循环正常工作

### 经验教训
1. 使用枚举时必须使用定义的值，避免硬编码字符串
2. 使用 mypy 或 pyright 等类型检查工具可以提前发现此类问题
3. Pydantic 的枚举验证很严格，错误信息清晰

---

**修复完成日期**: 2026-05-21 03:12:49
**验证状态**: ✅ 已验证
**文档生成者**: Claude Code Agent Debug Engine
