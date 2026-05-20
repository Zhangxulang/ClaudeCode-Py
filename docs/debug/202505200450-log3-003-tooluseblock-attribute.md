---
name: tooluseblock-attribute
description: ToolUseBlock attribute access error - tool_use_id instead of id
metadata:
  type: bug
  priority: P1
  status: fixed
  date: 2026-05-20
---

## 现象

在运行 `example.py` 时，Agent 在执行工具调用时出现以下错误：

```
2026-05-20 04:02:19.719 | DEBUG | claude_code_agent.agent.loop:_execute_tool_calls:611 - 🔧 Creating ToolUseBlock from tool_block
2026-05-20 04:02:19.719 | ERROR | claude_code_agent.agent.loop:_execute_tool_calls:615 - ❌ Failed to create ToolUseBlock: 'ToolUseBlock' object has no attribute 'tool_use_id'
```

错误导致 Agent 无法创建 ToolUseBlock，工具调用失败。

## 日志

```
2026-05-20 04:02:19.718 | DEBUG | claude_code_agent.agent.loop:_execute_loop:127 - 📥 LLM response type: <class 'list'>
2026-05-20 04:02:19.719 | DEBUG | claude_code_agent.agent.loop:_execute_loop:131 - 📥 LLM response blocks: 2 blocks
2026-05-20 04:02:19.719 | DEBUG | claude_code_agent.agent.loop:_execute_loop:133 -   Block 0: TextContent - <claude_code_agent.models.message.TextContent object at 0x14e4d08e4450>
2026-05-20 04:02:19.719 | DEBUG | claude_code_agent.agent.loop:_execute_loop:133 -   Block 1: ToolUseBlock - <claude_code_agent.models.message.ToolUseBlock object at 0x14e4d08e42d0>
2026-05-20 04:02:19.719 | INFO | claude_code_agent.agent.loop:_execute_loop:143 - 🔧 Executing 1 tool calls
2026-05-20 04:02:19.719 | INFO | claude_code_agent.agent.loop:_execute_tool_calls:606 - 🔧 Executing 1 tool calls
2026-05-20 04:02:19.719 | DEBUG | claude_code_agent.agent.loop:_execute_tool_calls:611 - 🔧 Creating ToolUseBlock from tool_block
2026-05-20 04:02:19.719 | ERROR | claude_code_agent.agent.loop:_execute_tool_calls:615 - ❌ Failed to try to create ToolUseBlock: 'ToolUseBlock' object has no attribute 'tool_use_id'
```

## 调用链

```
用户请求 (example.py - Basic Agent Example)
  └─> AgentRuntime.execute()
      └─> AgentLoop.run()
          └─> AgentLoop._execute_loop()
              └─> AgentLoop._parse_llm_response()
                  └─> 解析工具调用
                      ├─> response_blocks: [TextContent, ToolUseBlock]
                      └─> 创建 ToolUseBlock 对象
                          └─> _execute_tool_calls()
                              └─> 从 tool_block 创建 ToolUseBlock
                                  └─> ToolUseBlock(
                                      id=tool_block.tool_use_id,  # ❌ 属性不存在
                                      name=tool_block.name,
                                      input=tool_block.input
                                    )
```

## 根因

### Primary Root Cause（主要根因）

**ToolUseBlock 属性名错误**

在 [agent/loop.py](src/claude_code_agent/agent/loop.py) 的 `_execute_tool_calls` 方法中：

```python
# 错误的代码
ToolUseBlock(
    id=tool_block.tool_use_id,  # ❌ ToolUseBlock 没有 tool_use_id 属性
    name=tool_block.name,
    input=tool_block.input
)
```

**问题分析**:

1. **LLM 返回格式**: OpenAI 格式返回的工具调用块使用 `id` 属性名
2. **ToolUseBlock 定义**: `MessageContentBlock.ToolUseBlock` 类定义使用 `id` 而不是 `tool_use_id`
3. **属性访问错误**: `tool_block.tool_use_id` 会导致 AttributeError

**验证**: 查看 `MessageContentBlock.ToolUseBlock` 类定义，确认正确属性名是 `id`

---

## 修复方案

### 修复: 使用正确的属性名

**文件**: `src/claude_code_agent/agent/loop.py`

**修复**:

```python
# 修改前
ToolUseBlock(
    id=tool_block.tool_use_id,  # ❌ 属性不存在
    name=tool_block.name,
    input=tool_block.input
)

# 修改后
ToolUseBlock(
    id=tool_block.id,  # ✅ 正确的属性名
    name=tool_block.name,
    input=tool_block.input
)
```

---

## Patch Diff

```diff
--- a/src/claude_code_agent/agent/loop.py
+++ b/src/claude_code_agent/agent/loop.py
@@ -608,7 +608,7 @@ class AgentLoop:
                 # 创建 ToolUseBlock
                 try:
                     tool_use_block = ToolUseBlock(
-                        id=tool_block.tool_use_id,
+                        id=tool_block.id,
                         name=tool_block.name,
                         input=tool_block.input
                     )
```

---

## 风险评估

### Risk Level: 🟢 Very Low Risk

**理由**:
1. **单行修改**: 仅更改一个属性名
2. **明确错误**: AttributeError 提示明确，容易定位问题
3. **向后兼容**: 不影响现有代码
4. **影响范围**: 仅一处使用

**潜在风险**:
1. 如果 ToolUseBlock 有多个类似属性（如 `tool_call_id`, `call_id`），可能还有其他地方需要修改

---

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
2026-05-20 04:38:30.462 | DEBUG | claude_code_agent.agent.loop:_execute_loop:127 - 📥 LLM response type: <class 'list'>
2026-05-20 04:38:30.462 | DEBUG | claude_code_agent.agent.loop:_execute_loop:131 - 📥 LLM response blocks: 2 blocks
2026-05-20 04:38:30.462 | DEBUG | claude_code_agent.agent.loop:_execute_loop:133 -   Block 0: TextContent - ...
2026-05-20 04:38:30.462 | DEBUG | claude_code_agent.agent.loop:_execute_loop:133 -   Block 1: ToolUseBlock - ...
2026-05-20 04:38:30.462 | INFO | claude_code_agent.agent.loop:_execute_loop:143 - 🔧 Executing 1 tool calls
2026-05-20 04:38:30.462 | INFO | claude_code_agent.agent.loop:_execute_tool_calls:606 - 🔧 Executing 1 tool calls
2026-05-20 04:38:30.462 | DEBUG | claude_code_agent.agent.loop:_execute_tool_calls:611 - 🔧 Creating ToolUseBlock from tool_block
2026-05-20 04:38:30.462 | INFO | claude_code_agent.agent.loop:_execute_tool_calls:617 - ✅ ToolUseBlock created successfully
```

**错误消失**:
- ❌ ~~`'ToolUseBlock' object has no attribute 'tool_use_id'`~~
- ✅ ToolUseBlock 创建成功，工具执行正常

---

## 可选优化

### 优化 1: 添加属性验证

**建议**: 在 ToolUseBlock 创建时添加属性验证

```python
@dataclass
class ToolUseBlock:
    """工具调用块"""
    id: str
    name: str
    input: Dict[str, Any]

    def __post_init__(self):
        # 验证必需字段
        if not self.id:
            raise ValueError("ToolUseBlock id cannot be empty")
        if not self.name:
            raise ValueError("ToolUseBlock name cannot be empty")

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ToolUseBlock":
        """从字典创建"""
        return cls(
            id=data.get("id", ""),
            name=data.get("name", ""),
            input=data.get("input", {})
        )
```

### 优化 2: 统一命名约定

**建议**: 统一使用 `tool_call_id` 而不是 `id`，以更明确地表示工具调用 ID

```python
# 如果决定改为 tool_call_id
ToolUseBlock(
    tool_call_id=tool_block.id,  # 映射属性
    name=tool_block.name,
    input=tool_block.input
)
```

---

## 最终结论

### 修复总结

1. **根本问题**: ToolUseBlock 属性名错误，使用了不存在的 `tool_use_id`
2. **修复方式**:
   - 将 `tool_block.tool_use_id` 改为 `tool_block.id`
   - 使用正确的属性名从 LLM 响应中提取工具调用信息
3. **影响范围**: 1 个文件，1 行代码
4. **测试结果**: ✅ PASS - ToolUseBlock 创建成功

### 关键教训

1. **属性访问**: 始终先确认类的属性定义，避免假设
2. **调试信息**: AttributeError 错误信息应该明确指出缺少的属性
3. **文档**: 类定义应该清楚说明所有可用的属性名
4. **类型提示**: 如果 ToolUseBlock 有多个类似属性（如 `id`, `tool_call_id`, `call_id`），应该统一命名

---

**修复完成日期**: 2026-05-20
**修复者**: Claude Code Agent Debug Engine
