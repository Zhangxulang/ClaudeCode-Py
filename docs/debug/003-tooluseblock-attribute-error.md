---
name: tooluseblock-attribute-error
description: ToolUseBlock object has no attribute tool_use_id
metadata:
  type: bug
  priority: P0
  status: fixed
  date: 2026-05-20
---

## 现象

在运行 `example.py` 时，Agent 执行工具调用时出现以下错误：

```
❌ Agent loop error: 'ToolUseBlock' object has no attribute 'tool_use_id'
```

错误导致工具调用无法正常执行。

## 日志

```
2026-05-20 03:33:51.878 | INFO     | claude_code_agent.agent.loop:_execute_loop:143 - 🔧 Executing 1 tool calls
2026-05-20 03:33:51.878 | INFO     | claude_code_agent.agent.loop:_execute_tool_calls:606 - 🔧 Executing 1 tool calls
2026-05-20 03:33:51.878 | ERROR    | claude_code_agent.agent.loop:_execute_loop:166 - ❌ Agent loop error: 'ToolUseBlock' object has no attribute 'tool_use_id'
2026-05-20 03:33:51.878 | ERROR    | claude_code_agent.agent.loop:run:71 - ❌ Agent loop failed: 'ToolUseBlock' object has no attribute 'tool_use_id'
```

## 调用链

```
用户请求 (example.py)
  └─> AgentRuntime.execute()
      └─> AgentLoop.run()
          └─> AgentLoop._execute_loop()
              └─> AgentLoop._parse_text_tool_calls()
                  └─> 创建 ToolUseBlock
                      └─> ToolUseBlock.id 被设置 ✅
                  └─> AgentLoop._execute_tool_calls()
                      └─> ToolUseBlock.tool_use_id (错误！)
                          └─> AttributeError: 'ToolUseBlock' object has no attribute 'tool_use_id'
```

## 根因

### Primary Root Cause（主要根因）

**ToolUseBlock 属性名不一致**

在 `models/message.py` 中（第 36-64 行）：

```python
class ToolUseBlock:
    """工具调用块"""
    def __init__(
        self,
        tool_use_id: Optional[str] = None,
        name: Optional[str] = None,
        input: Optional[dict] = None
    ):
        self.type = ContentType.TOOL_USE
        self.id = tool_use_id or f"toolu_{uuid4().hex}"  # ✅ 设置 self.id
        self.name = name or ""
        self.input = input or {}

    def to_dict(self) -> dict:
        return {
            "type": self.type,
            "id": self.id,  # ✅ 返回 self.id
            "name": self.name,
            "input": self.input
        }
```

但在 `agent/loop.py` 中（第 610-614 行）：

```python
for tool_block in tool_blocks:
    # 创建工具调用
    tool_call = ToolCall(
        id=tool_block.tool_use_id,  # ❌ 错误！应该是 tool_block.id
        name=tool_block.name,
        input=tool_block.input
    )
```

### 问题分析

1. **ToolUseBlock 定义**: 使用 `self.id` 作为属性名
2. **代码访问**: 使用 `tool_block.tool_use_id`（不存在的属性）
3. **结果**: `AttributeError: 'ToolUseBlock' object has no attribute 'tool_use_id'`

## 修复方案

### 修改：修复属性名访问

**文件**: `agent/loop.py`

**问题**: 使用不存在的 `tool_use_id` 属性

**修复**: 将 `tool_block.tool_use_id` 改为 `tool_block.id`

```python
# 修复前
for tool_block in tool_blocks:
    # 创建工具调用
    tool_call = ToolCall(
        id=tool_block.tool_use_id,  # ❌ 属性不存在
        name=tool_block.name,
        input=tool_block.input
    )

# 修复后
for tool_block in tool_blocks:
    # 创建工具调用
    tool_call = ToolCall(
        id=tool_block.id,  # ✅ 使用正确的属性
        name=tool_block.name,
        input=tool_block.input
    )
```

## Patch Diff

```diff
--- a/agent/loop.py
+++ b/agent/loop.py
@@ -608,7 +608,7 @@ class AgentLoop:
         for tool_block in tool_blocks:
             # 创建工具调用
             tool_call = ToolCall(
-                id=tool_block.tool_use_id,
+                id=tool_block.id,
                 name=tool_block.name,
                 input=tool_block.input
             )
```

## 风险评估

### Risk Level: 🟢 Low Risk

**理由**:
1. **最小修改**: 只修改 1 行代码
2. **向后兼容**: 不改变公共 API 或行为
3. **单一职责**: 修复属性访问错误
4. **影响范围**: 仅影响工具调用执行逻辑

**潜在风险**:
- 无 - 这是一个简单的属性名修复

## 验证结果

### 测试环境

```bash
cd /home/zhangxulang/workspace/MY/my_ai_agent
python example.py
```

### 测试结果

✅ **PASS** - Bug #003 已修复

**修复后日志**:
```
2026-05-20 03:55:36.727 | INFO     | claude_code_agent.agent.loop:_execute_loop:143 - 🔧 Executing 1 tool calls
2026-05-20 03:55:36.727 | INFO     | claude_code_agent.agent.loop:_execute_tool_calls:606 - 🔧 Executing 1 tool calls
2026-05-20 03:55:36.727 | DEBUG    | claude_code_agent.agent.runtime:add_tool_call:180 - 🔧 Added tool call to history: bash
```

**错误消失**:
- ❌ ~~`'ToolUseBlock' object has no attribute 'tool_use_id'`~~
- ✅ 工具调用成功执行

**注意**: 出现了新的错误 `Object of type TextContent is not JSON serializable`，这是一个不同的问题（JSON 序列化问题），不是本次修复的 Bug #003。

## 可选优化

### 优化 1: 统一属性命名

**问题**: ToolUseBlock 使用 `self.id`，但构造函数参数使用 `tool_use_id`

**建议**: 统一使用一个名称

```python
class ToolUseBlock:
    def __init__(
        self,
        tool_use_id: Optional[str] = None,  # 保留这个参数
        name: Optional[str] = None,
        input: Optional[dict] = None
    ):
        self.type = ContentType.TOOL_USE
        self.id = tool_use_id or f"toolu_{uuid4().hex}"
        self.name = name or ""
        self.input = input or {}

        # 添加别名以确保向后兼容
        self.tool_use_id = self.id
```

### 优化 2: 添加类型验证

**建议**: 在 ToolUseBlock 初始化时验证属性

```python
def __init__(self, ...):
    # 验证必填字段
    if not self.name:
        raise ValueError("ToolUseBlock requires a 'name' parameter")
    if not self.id:
        self.id = f"toolu_{uuid4().hex}"

    # 验证 input 类型
    if self.input is not None and not isinstance(self.input, dict):
        raise TypeError(f"ToolUseBlock.input must be dict, got {type(self.input)}")
```

### 优化 3: 添加单元测试

**建议**: 添加测试覆盖工具调用执行

```python
def test_tool_use_block_execution():
    """测试工具调用块执行"""
    tool_block = ToolUseBlock(name="bash", input={"command": "ls"})

    # 验证属性存在
    assert hasattr(tool_block, "id")
    assert hasattr(tool_block, "name")
    assert hasattr(tool_block, "input")

    # 验证属性值
    assert tool_block.id
    assert tool_block.name == "bash"
    assert tool_block.input == {"command": "ls"}
```

## 最终结论

### 修复总结

1. **根本问题**: `ToolUseBlock` 定义使用 `self.id`，但代码访问 `tool_use_id`
2. **修复方式**: 将 `tool_block.tool_use_id` 改为 `tool_block.id`
3. **影响范围**: 最小（只修改 1 行代码）
4. **测试结果**: ✅ PASS - 工具调用可以正常执行

### 关键教训

1. **命名一致性**: 类属性名和参数名应该一致
2. **防御性编程**: 添加单元测试覆盖关键功能
3. **类型注解**: 使用类型注解明确 API 签名
4. **属性访问**: 确保访问的属性在类中存在

---

**修复完成日期**: 2026-05-20
**修复者**: Claude Code Agent Debug Engine
