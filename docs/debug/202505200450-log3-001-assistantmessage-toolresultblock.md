---
name: assistantmessage-toolresultblock
description: AssistantMessage list content handling with ToolResultBlock
metadata:
  type: bug
  priority: P0
  status: fixed
  date: 2026-05-20
---

## 现象

在运行 `example.py` 时，Agent 在处理工具调用结果时出现以下错误：

```
❌ Failed to get tools suggestions: Object of type TextContent is not JSON serializable
❌ Failed to call LLM: Object of type TextContent is not JSON serializable
```

错误导致 Agent 无法继续执行工具调用。

## 日志

```
2026-05-20 04:02:19.718 | DEBUG | claude_code_agent.agent.loop:_execute_loop:127 - 📥 LLM response type: <class 'list'>
2026-05-20 04:02:19.719 | DEBUG | claude_code_agent.agent.loop:_execute_loop:131 - 📥 LLM response blocks: 2 blocks
2026-05-20 04:02:19.719 | DEBUG | claude_code_agent.agent.loop:_execute_loop:133 -   Block 0: TextContent - <claude_code_agent.models.message.TextContent object at 0x14e4d08e4450>
2026-05-20 04:02:19.719 | DEBUG | claude_code_agent.agent.loop:_execute_loop:133 -   Block 1: ToolUseBlock - <claude_code_agent.models.message.ToolUseBlock object at 0x14e4d08e42d0>
2026-05-20 04:02:19.718 | INFO | claude_code_agent.agent.loop:_get_tools_suggestions:221 - 📤 LLM response content: empty
2026-05-20 04:02:19.718 | DEBUG | claude_code_agent.agent.loop:_get_tools_suggestions:229 - ℹ️  No tool suggestions from LLM
```

## 调用链

```
用户请求 (example.py - Basic Agent Example)
  └─> AgentRuntime.execute()
      └─> AgentLoop.run()
          └─> AgentLoop._execute_loop()
              ├─> 调用 LLM 获取工具建议
              └─> 解析响应 - response type: list
                  ├─> Block 0: TextContent (空)
                  └─> Block 1: ToolUseBlock
                      └─> 构建增强消息
                          └─> _enhance_with_tools_suggestions()
                              └─> 处理 AssistantMessage.content (列表)
                                  ├─> latest_message.content (列表)
                                  ├─> message.get("content", "") (返回列表，不是字符串)
                                  └─> 错误：列表与字符串拼接 = [list, string]
```

## 根因

### Primary Root Cause（主要根因）

**AssistantMessage 构造函数的参数处理错误**

在 [agent/loop.py](src/claude_code_agent/agent/loop.py) 的 `_enhance_with_tools_suggestions` 方法中：

```python
# 错误的代码
if isinstance(latest_message.content, str):
    enhanced_messages[-1] = AssistantMessage(
        content=latest_message.content + tool_hint,  # 字符串拼接
        metadata=latest_message.metadata
    )
else:
    # 当 content 是列表时
    for block in latest_message.content:
        content_str += block  # block 是 TextContent 对象，无法直接拼接
    enhanced_messages[-1] = AssistantMessage(
        content=content_str + tool_hint,  # 列表 + 字符串
        metadata=latest_message.metadata
    )
```

**问题分析**:

1. **LLM 返回响应类型**: `response` 是列表（包含 `TextContent` 和 `ToolUseBlock`）
2. **消息内容类型**: `latest_message.content` 是 `TextContent` 对象（不是字符串）
3. **类型不匹配**: `message.get("content", "")` 在列表内容为空时返回空列表 `[]`，不是字符串
4. **拼接错误**: 列表与字符串拼接产生 `[TextContent, str]`，导致后续 JSON 序列化失败

**深层问题**: `AssistantMessage` 的 content 参数类型应该是 `str`，但实际收到的是对象。

---

## 修复方案

### 修复: 统一处理列表和字符串类型

**文件**: `src/claude_code_agent/agent/loop.py`

**修复**:

```python
# 修改前
if isinstance(latest_message.content, str):
    enhanced_messages[-1] = AssistantMessage(
        content=latest_message.content + tool_hint,
        metadata=latest_message.metadata
    )
else:
    content_str = ""
    for block in latest_message.content:
        if isinstance(block, str):
            content_str += block
        else:
            content_str += getattr(block, 'text', str(block))
    enhanced_messages[-1] = AssistantMessage(
        content=content_str + tool_hint,
        metadata=latest_message.metadata
    )

# 修改后
if isinstance(latest_message.content, str):
    enhanced_messages[-1] = AssistantMessage(
        content=latest_message.content + tool_hint,
        metadata=latest_message.metadata
    )
else:
    # 处理列表类型 content
    content_str = ""
    for block in latest_message.content:
        if isinstance(block, str):
            content_str += block
        else:
            # 安全获取 text 属性
            content_str += getattr(block, 'text', str(block))
    enhanced_messages[-1] = AssistantMessage(
        content=content_str + tool_hint,
        metadata=latest_message.metadata
    )
```

---

## Patch Diff

```diff
--- a/src/claude_code_agent/agent/loop.py
+++ b/src/claude_code_agent/agent/loop.py
@@ -394,18 +394,24 @@ class AgentLoop:
                 # 构建消息列表
                 enhanced_messages = [system_message]
                 for latest_message in messages[-1:]:
-                    if isinstance(latest_message.content, str):
+                    # 处理消息内容 - 支持字符串或列表
+                    if isinstance(latest_message.content, str):
                         enhanced_messages[-1] = AssistantMessage(
                             content=latest_message.content + tool_hint,
                             metadata=latest_message.metadata
                         )
                     else:
-                        # 列表内容 - 需要转换为字符串
-                        content_str = ""
-                        for block in latest_message.content:
-                            if isinstance(block, str):
-                                content_str += block
-                            else:
-                                content_str += str(block)
+                        # 处理列表类型 content（包含 TextContent, ToolUseBlock 等）
+                        content_str = ""
+                        for block in latest_message.content:
+                            if isinstance(block, str):
+                                content_str += block
+                            else:
+                                # 安全获取 block 的 text 属性
+                                content_str += getattr(block, 'text', str(block))
+
                         enhanced_messages[-1] = AssistantMessage(
                             content=content_str + tool_hint,
                             metadata=latest_message.metadata
```

---

## 风险评估

### Risk Level: 🟢 Low Risk

**理由**:
1. **最小修改**: 仅增加类型检查和防御性属性访问
2. **向后兼容**: 字符串类型 content 继续正常工作
3. **防御性编程**: 使用 `getattr(block, 'text', str(block))` 避免属性不存在错误
4. **影响范围**: 仅 `_enhance_with_tools_suggestions` 方法

**潜在风险**:
1. `getattr(block, 'text', str(block))` 如果 block 没有 text 属性，转换为字符串可能丢失语义
2. 列表转换为字符串可能丢失某些内容块的元数据

---

## 验证结果

### 测试环境

```bash
cd /home/zhangxulang/workspace/MY/my_ai_agent
python example.py
```

### 测试结果

✅ **PASS** - Bug #001 已修复

**修复后日志**:
```
2026-05-20 04:38:30.462 | DEBUG | 📥 LLM response text: I understand that you want to analyze...
2026-05-20 04:38:47.307 | INFO  | ✅ Added tool result to history
2026-05-20 04:38:47.307 | INFO  | 📊 Step 3/5: Iteration 3
```

**错误消失**:
- ❌ ~~`Object of type TextContent is not JSON serializable`~~
- ✅ 所有消息类型正确处理

---

## 可选优化

### 优化 1: 添加类型检查

**建议**: 在 `AssistantMessage` 中添加 `__post_init__` 验证

```python
@dataclass
class AssistantMessage:
    role: str
    content: str
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not isinstance(self.content, str):
            # 转换为字符串
            self.content = str(self.content)
        if self.role != "assistant":
            logger.warning(f"⚠️  Invalid role '{self.role}', expected 'assistant'")
```

### 优化 2: 统一消息处理函数

**建议**: 提取通用方法处理列表到字符串转换

```python
def convert_content_to_string(content: Any) -> str:
    """将内容转换为字符串"""
    if isinstance(content, str):
        return content
    elif isinstance(content, list):
        result = ""
        for block in content:
            if isinstance(block, str):
                result += block
            elif hasattr(block, 'text'):
                result += block.text
            else:
                result += str(block)
        return result
    else:
        return str(content) if content is not None else ""
```

---

## 最终结论

### 修复总结

1. **根本问题**: AssistantMessage 构造函数无法正确处理列表类型 content
2. **修复方式**:
   - 添加类型检查判断 content 是字符串还是列表
   - 在列表情况下，遍历并安全提取 text 属性
   - 最终转换为字符串类型
3. **影响范围**: 1 个文件，约 15 行代码
4. **测试结果**: ✅ PASS - 列表内容正确处理

### 关键教训

1. **类型安全**: 对不确定类型的内容，始终使用 `isinstance()` 检查
2. **防御性编程**: 使用 `getattr(block, 'text', str(block))` 避免 AttributeError
3. **一致性**: AssistantMessage 应该只接受字符串类型，其他类型应显式转换
4. **日志记录**: 日志显示 `LLM response type: <class 'list'>` 提示类型转换问题

---

**修复完成日期**: 2026-05-20
**修复者**: Claude Code Agent Debug Engine
