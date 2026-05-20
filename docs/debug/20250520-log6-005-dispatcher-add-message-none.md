# Bug #005: dispatcher 错误插入 None 到 AgentContext.messages

**现象**: `'NoneType' object has no attribute 'type'`
**严重度**: P0 - 根因 Bug（导致 Agent 无法正常迭代和复用）
**模块**: `src/claude_code_agent/tools/dispatcher.py`
**状态**: ✅ 已修复

---

## 现象

Agent 在执行完第一轮迭代后，第二轮迭代立即崩溃：

```
ERROR | _get_tools_suggestions:234 - ❌ Failed to get tools suggestions: 'NoneType' object has no attribute 'type'
ERROR | _call_llm:599 - ❌ Failed to call LLM: 'NoneType' object has no attribute 'type'
ERROR | _execute_loop:166 - ❌ Agent loop error: 'NoneType' object has no attribute 'type'
```

且首次失败后，同一 `AgentRuntime` 的下一个 prompt 也立即失败（无需 API 调用）：

```
_build_initial_messages → get_user_prompt() → msg.type 时 msg 为 None
```

---

## 日志

```
Step 1/3: Iteration 1   [正常]
  _get_tools_suggestions → [suggestion]
  _call_llm → 响应包含 tool_blocks
  _execute_tool_calls → bash 执行 (success: False, 0ms)
  add_tool_result → ✅ ToolResultBlock 已追加
Step 2/3: Iteration 2   [崩溃]
  _get_tools_suggestions:234 → 异常被捕获
  _call_llm:599 → 异常传播到最外层

Context messages 状态:
  [0] SystemMessage          (type="system")
  [1] AssistantMessage        (type="assistant")
  [2] AssistantMessage        (type="assistant")
  [3] NoneType ← 污染的元凶！
  [4] ToolResultBlock         (type=ContentType.TOOL_RESULT)
  [5] AssistantMessage        (type="assistant", error msg)
```

---

## 调用链

### Root Cause 调用链

```
_execute_tool_calls (loop.py:602)
  └─ _execute_tool(tool_call) → 调用 dispatcher.dispatch
       └─ dispatcher.py:105  execution_context.tool_use_id = tool_call.id
       └─ dispatcher.py:125  context.add_message(context.get_message_by_uuid(context.tool_use_id))
                               ↑                         ↑
                          context.tool_use_id=None   get_message_by_uuid(None) → None
                                                     context.add_message(None) → 追加 None!
```

**关键错误**：`execution_context` 是新创建的 ToolExecutionContext（第104行），`execution_context.tool_use_id` 被设置（第105行）。但第125行访问的是 `context.tool_use_id`（原始参数），而不是 `execution_context.tool_use_id`。原始参数的 `tool_use_id` 从未被设置，值为 `None`。

### Cascade Path 1 — 迭代2崩溃

```
context.messages = [SystemMessage, AssistantMessage, AssistantMessage, |NONE|, ToolResultBlock]
                                                                        ↑
_execute_loop 迭代2:
  _get_tools_suggestions() → 遍历 context.messages[-10:] → msg=None → msg.type → 异常(被捕获, 返回[])
  _enhance_with_tools_suggestions(all_messages, []) → enhanced = all_messages.copy()
  _call_llm(enhanced) → 遍历 enhanced → msg=None → msg.type → AttributeError → 传播落地
```

### Cascade Path 2 — 后续 prompt 立即崩溃

```
AgentRuntime 复用（example_with_memory 中 3 个 prompt 用同一 runtime）

第2个prompt:
  execute("The API should use FastAPI")
    → context.add_message(UserMessage(content=...))   [追加]
    → self.loop.run()
      → _build_initial_messages()
        → get_user_prompt()
          → 遍历 self.messages   [仍含前次残留的 None]
          → msg=None → msg.type → AttributeError → 传播
```

---

## 根因分析

### 直接原因

`dispatcher.py:125`：
```python
context.add_message(context.get_message_by_uuid(context.tool_use_id))
```

- `context.tool_use_id` 值始终为 `None`（未设置过）
- `get_message_by_uuid(None)` 在消息列表中搜索 `.uuid == None`，永远找不到（没有任何消息的 uuid 为 None）
- 返回 `None`
- `context.add_message(None)` → `self.messages.append(None)` → 往 AgentContext.messages 列表插入了 None

### 更深层原因

即使修复了 `context.tool_use_id` → `execution_context.tool_use_id`，`get_message_by_uuid` 仍然永远返回 None：

| 值 | 格式 | 谁持有 |
|---|------|-------|
| `execution_context.tool_use_id` | `"toolu_{uuid4().hex}"` | ToolUseBlock.id、ToolCall.id |
| `message.uuid` | `"a1b2c3d4..."`（纯 hex） | SystemMessage/AssistantMessage/UserMessage |

消息的 `.uuid` 和 tool call 的 `.id` 是**两个不同的 UUID 体系**。`get_message_by_uuid` 搜索的是 `.uuid`，但传入的是 `tool_call.id` 格式的字符串，永远匹配不上。

### 本质原因

第125行的意图是"记录工具使用"，但其实现（用 tool_use_id 去匹配 message.uuid）从设计上就是错误的。该行代码在第一次执行 `dispatch` 后就必然向 `self.messages` 追加 `None`。

---

## 修复方案

**方案**: 删除永远返回 `None` 的 `get_message_by_uuid` + `add_message` 调用。

**理由**:
1. `get_message_by_uuid(execution_context.tool_use_id)` 永远返回 `None`
2. `add_message(None)` 持续向消息列表插入污染数据
3. 该行代码注释为"记录工具使用"，但从未正常工作过
4. 工具执行的记录已经在 `loop.py::_execute_tool_calls` 中通过 `add_tool_call` 和 `add_tool_result` 完整记录

## Patch Diff

```diff
# tools/dispatcher.py

-        # 6. 记录工具使用
-        context.add_message(context.get_message_by_uuid(context.tool_use_id))
-
         # 7. 执行后处理钩子
```

**修改**: 删除 `dispatcher.py` 第124-126行（注释 + 无效的 add_message 调用）。

## 风险评估

| 维度 | 评估 |
|------|------|
| 回归风险 | 🟢 **低**。删除的代码从未产生过有效功能（始终追加 None），移除后不会有功能性副作用 |
| 影响范围 | 仅使用 `ToolDispatcher.dispatch` 的工具执行流程 |
| 兼容性 | 🟢 不影响 API/配置/三方集成 |
| 连锁影响 | ✅ 修复此根因后，Basic Agent 和 Memory Example 场景均能正常运行至 max_iterations |

## 验证结果

**修复前** context.messages 包含 None：
```
[0] SystemMessage       [1] AssistantMessage    [2] AssistantMessage
[3] NoneType          ← 污染数据
[4] ToolResultBlock     [5] AssistantMessage (error)
```

**修复后** context.messages 全部有效：
```
[0] SystemMessage       [1] AssistantMessage    [2] AssistantMessage
[3] ToolResultBlock     [4] AssistantMessage    [5] ToolResultBlock
[6] AssistantMessage    [7] ToolResultBlock
```

**修复状态**:
- ✅ Agent 完成全部 max_iterations（3次）
- ✅ 无 `_get_tools_suggestions` 异常
- ✅ 无 `_call_llm` 异常
- ✅ 无 `None` 残留

## 可选优化建议

1. **防御性检查**：`get_user_prompt()` 和 `_call_llm()` 中增加 `msg is not None` 过滤
2. **UUID 体系统一**：明确 `message.uuid` 和 `tool_call.id` 的关系，避免未来类型混淆
3. **复用重置**：`AgentRuntime.execute()` 在开头的 `try` 中清理上一次失败的残留 None（但根因修复后不需要）

## 最终结论

该 Bug 属于 **数据结构污染型根因 Bug**。一行看似无害的 `context.add_message(context.get_message_by_uuid(...))` 因为 `tool_use_id` 与 `message.uuid` 之间的 UUID 格式不匹配，持续向 AgentContext 的消息列表追加 `None` 对象。这个 `None` 随后在所有遍历 `context.messages` 的代码路径中引发 `'NoneType' object has no attribute 'type'` 异常，且跨 prompt 调用时因消息列表不重置导致级联崩溃。

**最小修改原则**：直接删除这行永远返回 `None` 的代码，而非增加防御性检查绕过表面症状。
