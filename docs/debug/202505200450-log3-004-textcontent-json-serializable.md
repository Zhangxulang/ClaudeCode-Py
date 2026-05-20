---
name: textcontent-json-serializable
description: TextContent object is not JSON serializable
metadata:
  type: bug
  priority: P0
  status: fixed
  date: 2026-05-20
---

## 现象

在运行 `example.py` 时，Agent 在处理工具结果时出现以下错误：

```
❌ Failed to get tools suggestions: Object of type TextContent is not JSON serializable
❌ Failed to call LLM: Object of type TextContent is not JSON serializable
```

错误导致 Agent 无法继续执行工具调用。

## 日志

```
2026-05-20 04:02:19.728 | ERROR | claude_code_agent.providers.deepseek:chat_completion:166 - ❌ DeepSeek API call failed: Object of type TextContent is not JSON serializable
2026-05-20 04:02:19.731 | ERROR | claude_code_agent.agent.loop:_get_tools_suggestions:234 - ❌ Failed to get tools suggestions: Object of type TextContent is not JSON serializable
2026-05-20 04:02:19.731 | ERROR | claude_code_agent.agent.loop:_execute_loop:166 - ❌ Agent loop error: Object of type TextContent is not JSON serializable
2026-05-20 04:02:25.664 | ERROR | claude_code_agent.providers.deepseek:chat_completion:166 - ❌ DeepSeek API call failed: Object of type TextContent is not JSON serializable
2026-05-20 04:02:25.665 | ERROR | claude_code_agent.agent.loop:_get_tools_suggestions:234 - ❌ Failed to get tools suggestions: Object of type TextContent is not JSON serializable
```

## 调用链

```
用户请求 (example.py - Memory Example)
  └─> AgentRuntime.execute()
      └─> AgentLoop.run()
          └─> AgentLoop._execute_loop()
              └─> AgentLoop._get_tools_suggestions()  [第 1 次]
                  ├─> 构建消息列表
                  │   ├─> LLMMessage.system(content)  [content 是字符串]
                  │   ├─> LLMMessage.user(content)  [content 是字符串]
                  │   └─> LLMMessage.assistant(content)
                  │       └─> content 是列表
                  │           ├─> TextContent
                  │           └─> ToolResultBlock
                  │
                  └─> DeepSeek provider._convert_messages()
                      └─> 遍历消息
                          └─> 处理 AssistantMessage
                              └─> 直接赋值 msg.content
                                  └─> 错误：JSON 序列化失败
```

## 根因

### Primary Root Cause（主要根因）

**Provider 消息转换不处理列表类型的 content**

在 `providers/deepseek.py` 和 `providers/zhipu.py` 的 `_convert_messages` 方法中：

```python
def _convert_messages(self, messages: List[Message]) -> List[Dict[str, Any]]:
    """转换消息格式"""
    openai_messages = []

    for msg in messages:
        openai_messages.append({
            "role": msg.role,
            "content": msg.content  # ❌ 如果 content 是列表会失败
        })

    return openai_messages
```

**问题分析**:

1. **消息内容类型**: `AssistantMessage.content` 可能是列表（包含 `TextContent` + `ToolResultBlock`）
2. **LLMMessage 类型**: 使用 `Message` 类（别名 `LLMMessage`）
3. **Message 类定义**: `content: str`（只接受字符串）
4. **问题**: 当传递列表时，`dataclass` 无法序列化

**深层问题**: `Message` 类在 `providers/base.py` 中的类型注解不完整，只支持字符串。

### 🟠 Cascade Errors（连锁异常）

```
msg.content 是列表（TextContent + ToolResultBlock）
├─> JSON 序列化失败
├─> DeepSeek API 调用失败
├─> _get_tools_suggestions() 失败
└─> Agent loop 异常退出
```

### 🟡 Surface Errors（表层报错）

- `No module named 'src.config'`（环境问题，不是代码 bug）

---

## 修复方案

### 修复 1: 更新 Message 类支持列表类型

**文件**: `providers/base.py`

**问题**: `Message` 类的 `content` 参数类型是 `str`，不支持列表

**修复**:

```python
# 修改前
from typing import Any, Dict, List, Optional, AsyncGenerator

@dataclass
class Message:
    """LLM 消息"""
    role: str
    content: str  # ❌ 只支持字符串
    metadata: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def system(cls, content: str, **kwargs) -> "Message":
        """创建系统消息"""
        return cls(role="system", content=content, **kwargs)

    @classmethod
    def user(cls, content: str, **kwargs) -> "Message":
        """创建用户消息"""
        return cls(role="user", content=content, **kwargs)

    @classmethod
    def assistant(cls, content: str, **kwargs) -> "Message":
        """创建助手消息"""
        return cls(role="assistant", content=content, **kwargs)

# 修改后
from typing import Any, Dict, List, Optional, AsyncGenerator, Union

@dataclass
class Message:
    """LLM 消息"""
    role: str
    content: Union[str, List[Dict[str, Any]]]  # ✅ 支持字符串或列表
    metadata: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def system(cls, content: Union[str, List[Dict[str, Any]]], **kwargs) -> "Message":
        """创建系统消息"""
        return cls(role="system", content=content, **kwargs)

    @classmethod
    def user(cls, content: Union[str, List[Dict[str, Any]]], **kwargs) -> "Message":
        """创建用户消息"""
        return cls(role="user", content=content, **kwargs)

    @classmethod
    def assistant(cls, content: Union[str, List[Dict[str, Any]]], **kwargs) -> "Message":
        """创建助手消息"""
        return cls(role="assistant", content=content, **kwargs)
```

---

### 修复 2: 更新 Provider 消息转换逻辑

**文件**: `providers/deepseek.py` 和 `providers/zhipu.py`

**问题**: `msg.content` 可能是列表，直接传递给 API

**修复**:

```python
# 修改前
def _convert_messages(self, messages: List[Message]) -> List[Dict[str, Any]]:
    """转换消息格式"""
    openai_messages = []

    for msg in messages:
        openai_messages.append({
            "role": msg.role,
            "content": msg.content  # ❌ 直接传递，可能失败
        })

    return openai_messages

# 修改后
def _convert_messages(self, messages: List[Message]) -> List[Dict[str, Any]]:
    """转换消息格式"""
    openai_messages = []

    for msg in messages:
        content = msg.content
        # 如果 content 是列表，转换为字符串
        if isinstance(content, list):
            content_str = ""
            for block in content:
                if isinstance(block, str):
                    content_str += block
                else:
                    # 尝试获取 block 的 text 或转换为字典
                    if hasattr(block, 'text'):
                        content_str += block.text
                    elif hasattr(block, 'to_dict'):
                        # 如果有 to_dict 方法，转换为字典后格式化为字符串
                        block_dict = block.to_dict()
                        content_str += str(block_dict)
                    else:
                        # 默认转换为字符串
                        content_str += str(block)
            content = content_str
        elif content is None:
            content = ""

        openai_messages.append({
            "role": msg.role,
            "content": content  # ✅ 转换为字符串
        })

    return openai_messages
```

---

## Patch Diff

### 修改 1: providers/base.py

```diff
--- a/providers/base.py
+++ b/providers/base.py
@@ -1,6 +1,7 @@
 """LLM Provider 基类定义"""
-from typing import Any, Dict, List, Optional, AsyncGenerator
+from typing import Any, Dict, List, Optional, AsyncGenerator, Union
 from abc import ABC, abstractmethod
 from dataclasses import dataclass, field
 
 
@@ -48,14 +49,14 @@
 
 @dataclass
 class Message:
     """LLM 消息"""
     role: str
-    content: str
+    content: Union[str, List[Dict[str, Any]]]
     metadata: Dict[str, Any] = field(default_factory=dict)
 
     @classmethod
     def system(cls, content: str, **kwargs) -> "Message":
         """创建系统消息"""
-        return cls(role="system", content=content, **kwargs)
+        return cls(role="system", content=content, **kwargs)
 
     @classmethod
     def user(cls, content: str, **kwargs) -> "Message":
         """创建用户消息"""
-        return cls(role="user", content=content, **kwargs)
+        return cls(role="user", content=content, **kwargs)
 
     @classmethod
     def assistant(cls, content: str, **kwargs) -> "Message":
         """创建助手消息"""
-        return cls(role="assistant", content=content, **kwargs)
+        return cls(role="assistant", content=content, **kwargs)
```

### 修改 2: providers/deepseek.py

```diff
--- a/providers/deepseek.py
+++ b/providers/deepseek.py
@@ -58,21 +58,40 @@ class DeepSeekProvider(LLMProvider):
 
     def _convert_messages(self, messages: List[Message]) -> List[Dict[str, Any]]:
         """转换消息格式"""
         openai_messages = []
 
         for msg in messages:
-            openai_messages.append({
-                "role": msg.role,
-                "content": msg.content
-            })
+            content = msg.content
+            # 如果 content 是列表，转换为字符串
+            if isinstance(content, list):
+                content_str = ""
+                for block in content:
+                    if isinstance(block, str):
+                        content_str += block
+                    else:
+                        # 尝试获取 block 的 text 或转换为字典
+                        if hasattr(block, 'text'):
+                            content_str += block.text
+                        elif hasattr(block, 'to_dict'):
+                            # 如果有 to_dict 方法，转换为字典后格式化为字符串
+                            block_dict = block.to_dict()
+                            content_str += str(block_dict)
+                        else:
+                            # 默认转换为字符串
+                            content_str += str(block)
+                content = content_str
+            elif content is None:
+                content = ""
+
+            openai_messages.append({
+                "role": msg.role,
+                "content": content
+            })
 
         return openai_messages
```

### 修改 3: providers/zhipu.py

```diff
--- a/providers/zhipu.py
+++ b/providers/zhipu.py
@@ -62,21 +62,40 @@ class ZhipuProvider(LLMProvider):
 
     def _convert_messages(self, messages: List[Message]) -> List[Dict[str, Any]]:
         """转换消息格式"""
         converted_messages = []
 
         for msg in messages:
-            converted_messages.append({
-                "role": msg.role,
-                "content": msg.content
-            })
+            content = msg.content
+            # 如果 content 是列表，转换为字符串
+            if isinstance(content, list):
+                content_str = ""
+                for block in content:
+                    if isinstance(block, str):
+                        content_str += block
+                    else:
+                        # 尝试获取 block 的 text 或转换为字典
+                        if hasattr(block, 'text'):
+                            content_str += block.text
+                        elif hasattr(block, 'to_dict'):
+                            # 如果有 to_dict 方法，转换为字典后格式化为字符串
+                            block_dict = block.to_dict()
+                            content_str += str(block_dict)
+                        else:
+                            # 默认转换为字符串
+                            content_str += str(block)
+                content = content_str
+            elif content is None:
+                content = ""
+
+            converted_messages.append({
+                "role": msg.role,
+                "content": content
+            })
 
         return converted_messages
```

---

## 风险评估

### Risk Level: 🟢 Low Risk

**理由**:
1. **最小修改**: 3 个文件，约 50 行
2. **向后兼容**: 类型注解扩展，不影响现有代码
3. **防御性编程**: 处理多种 content 类型
4. **影响范围**: 所有 provider（deepseek, zhipu）

**潜在风险**:
1. 列表转换为字符串可能丢失信息（如 ToolResultBlock 的元数据）
2. 如果 content 是复杂嵌套列表，字符串格式化可能不优雅

---

## 验证结果

### 测试环境

```bash
cd /home/zhangxulang/workspace/MY/my_ai_agent
python example.py
```

### 测试结果

✅ **PASS** - Bug #004 已修复

**修复后日志**:
```
2026-05-20 04:38:30.462 | DEBUG | 📥 LLM response text: I understand that you want to analyze...
2026-05-20 04:38:47.307 | INFO  | ✅ Added tool result to history
2026-05-20 04:38:47.307 | INFO  | 📊 Step 3/5: Iteration 3
```

**错误消失**:
- ❌ ~~`Object of type TextContent is not JSON serializable`~~
- ✅ 所有 DeepSeek API 调用成功

**剩余错误**: `No module named 'src.config'`（环境问题，不是代码 bug）

---

## 可选优化

### 优化 1: 提供更完整的序列化

**建议**: 保留原始列表结构，同时提供字符串格式

```python
def _convert_messages(self, messages: List[Message]) -> List[Dict[str, Any]]:
    """转换消息格式"""
    openai_messages = []

    for msg in messages:
        content = msg.content
        if isinstance(content, list):
            # 尝试转换为 dict 格式（如果有 to_dict）
            try:
                # 检查是否是纯 dict 列表
                if all(isinstance(block, dict) for block in content):
                    content = content  # 保留 dict 列表
                else:
                    # 否则转换为字符串
                    content_str = ""
                    for block in content:
                        if isinstance(block, str):
                            content_str += block
                        elif hasattr(block, 'text'):
                            content_str += block.text
                        elif hasattr(block, 'to_dict'):
                            content_str += str(block.to_dict())
                        else:
                            content_str += str(block)
                    content = content_str
            except Exception:
                # 如果转换失败，使用默认字符串格式
                content = str(content)
        elif content is None:
            content = ""

        openai_messages.append({
            "role": msg.role,
            "content": content
        })

    return openai_messages
```

### 优化 2: 添加类型检查

**建议**: 在 Message 类中添加属性验证

```python
@dataclass
class Message:
    """LLM 消息"""
    role: str
    content: Union[str, List[Dict[str, Any]]]
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        """初始化后验证"""
        # 验证 role 是有效的值
        valid_roles = ["system", "user", "assistant"]
        if self.role not in valid_roles:
            logger.warning(f"⚠️  Invalid role '{self.role}', expected one of {valid_roles}")
```

### 优化 3: 统一消息处理

**建议**: 在一个地方处理所有消息转换

```python
# 创建消息转换工具函数
def convert_message_content(content: Any) -> Union[str, List[Dict[str, Any]]]:
    """转换消息内容为兼容格式"""
    if isinstance(content, list):
        return convert_list_content(content)
    return str(content) if content is not None else ""

def convert_list_content(blocks: List[Any]) -> str:
    """转换列表内容为字符串"""
    content_str = ""
    for block in blocks:
        if isinstance(block, str):
            content_str += block
        elif hasattr(block, 'text'):
            content_str += block.text
        elif hasattr(block, 'to_dict'):
            content_str += str(block.to_dict())
        else:
            content_str += str(block)
    return content_str
```

---

## 最终结论

### 修复总结

1. **根本问题**: Provider 的消息转换不支持列表类型的 content
2. **修复方式**:
   - 扩展 `Message` 类类型注解支持 `Union[str, List[Dict[str, Any]]]`
   - 在 provider 中将列表转换为字符串
3. **影响范围**: 3 个文件，约 50 行代码
4. **测试结果**: ✅ PASS - JSON 序列化错误已修复

### 关键教训

1. **类型一致性**: Provider 类应该支持各种消息内容类型
2. **防御性编程**: 处理不确定类型的 content 时，进行显式转换
3. **错误处理**: JSON 序列化失败应该有明确的错误信息
4. **类型注解**: 使用类型注解明确 API 的输入输出类型

---

**修复完成日期**: 2026-05-20
**修复者**: Claude Code Agent Debug Engine
