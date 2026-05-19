"""Auto Memory 实现"""
import asyncio
from typing import Any, Dict, List, Optional
from loguru import logger

from .manager import MemoryManager
from ..models.memory import Memory, MemoryType


class AutoMemoryConfig:
    """自动记忆配置"""
    # 记忆类型
    decision_types: List[str] = ["decision", "choice", "prefer", "rule"]
    preference_types: List[str] = ["like", "dislike", "prefer", "avoid"]
    context_types: List[str] = ["context", "background", "setup", "configuration"]
    best_practice_types: List[str] = ["best practice", "pattern", "convention", "style"]

    # 记忆强度阈值
    min_confidence: float = 0.7
    max_memory_length: int = 500

    # 提取规则
    extract_on_messages: int = 3
    extract_on_tool_calls: int = 2


class AutoMemory:
    """自动记忆提取器"""

    def __init__(self, config: Optional[AutoMemoryConfig] = None):
        self.config = config or AutoMemoryConfig()
        self.memory_manager = MemoryManager()
        self._extraction_history = []

    async def extract_from_messages(
        self,
        messages: List[Any],
        context: Optional[Dict[str, Any]] = None
    ) -> List[Memory]:
        """从消息中提取记忆"""
        memories = []

        # 分析最近的消息
        recent_messages = messages[-self.config.extract_on_messages:]

        for msg in recent_messages:
            extracted = self._extract_memory_from_message(msg)

            if extracted:
                memories.extend(extracted)

        # 检查上下文变化
        if context and self._has_context_changes(context):
            new_memories = self._extract_from_context(context)
            memories.extend(new_memories)

        # 保存提取的记忆
        added = self.memory_manager.add_memories(memories)
        from datetime import datetime
        self._extraction_history.append({
            "type": "messages",
            "count": len(memories),
            "added": added,
            "timestamp": datetime.now().isoformat()
        })

        logger.info(f"✅ Extracted {len(memories)} memories from messages ({added} added)")
        return memories

    async def extract_from_tool_calls(
        self,
        tool_calls: List[Any]
    ) -> List[Memory]:
        """从工具调用中提取记忆"""
        memories = []

        # 分析工具调用
        recent_calls = tool_calls[-self.config.extract_on_tool_calls:]

        for call in recent_calls:
            extracted = self._extract_memory_from_tool_call(call)

            if extracted:
                memories.extend(extracted)

        # 保存提取的记忆
        added = self.memory_manager.add_memories(memories)
        from datetime import datetime
        self._extraction_history.append({
            "type": "tool_calls",
            "count": len(memories),
            "added": added,
            "timestamp": datetime.now().isoformat()
        })

        logger.info(f"✅ Extracted {len(memories)} memories from tool calls ({added} added)")
        return memories

    async def extract_from_context(
        self,
        context: Dict[str, Any]
    ) -> List[Memory]:
        """从上下文中提取记忆"""
        memories = []

        # 提取决策
        if "decisions" in context:
            for decision in context["decisions"]:
                memories.append(Memory(
                    file=self._generate_filename(MemoryType.PROJECT_SCOPE),
                    id=self._generate_id(decision),
                    type=MemoryType.PROJECT_SCOPE,
                    content=decision,
                    confidence=0.8
                ))

        # 提取偏好
        if "preferences" in context:
            for pref in context["preferences"]:
                memories.append(Memory(
                    file=self._generate_filename(MemoryType.USER_SCOPE),
                    id=self._generate_id(pref),
                    type=MemoryType.USER_SCOPE,
                    content=pref,
                    confidence=0.9
                ))

        # 提取上下文信息
        if "context" in context:
            memories.append(Memory(
                file=self._generate_filename(MemoryType.PROJECT_SCOPE),
                id=self._generate_id(context["context"]),
                type=MemoryType.PROJECT_SCOPE,
                content=context["context"],
                confidence=0.7
            ))

        return memories

    async def get_relevant_memories(
        self,
        query: str,
        limit: int = 10
    ) -> List[Memory]:
        """获取相关记忆"""
        results = self.memory_manager.search_memories(query, limit)
        return [memory for memory, _ in results]

    def _extract_memory_from_message(self, message: Any) -> List[Memory]:
        """从消息中提取记忆"""
        memories = []

        # 提取消息内容
        content = self._extract_message_content(message)

        # 检查决策类型
        if self._is_decision(content):
            memories.append(Memory(
                file=self._generate_filename(MemoryType.USER_SCOPE),
                id=self._generate_id(content),
                type=MemoryType.USER_SCOPE,
                content=self._truncate_content(content),
                confidence=0.8
            ))

        # 检查偏好类型
        if self._is_preference(content):
            memories.append(Memory(
                file=self._generate_filename(MemoryType.USER_SCOPE),
                id=self._generate_id(content),
                type=MemoryType.USER_SCOPE,
                content=self._truncate_content(content),
                confidence=0.9
            ))

        # 检查最佳实践
        if self._is_best_practice(content):
            memories.append(Memory(
                file=self._generate_filename(MemoryType.PROJECT_SCOPE),
                id=self._generate_id(content),
                type=MemoryType.PROJECT_SCOPE,
                content=self._truncate_content(content),
                confidence=0.85
            ))

        return memories

    def _extract_memory_from_tool_call(self, call: Any) -> List[Memory]:
        """从工具调用中提取记忆"""
        memories = []

        # 获取工具调用内容
        tool_name = getattr(call, "name", "")
        tool_input = getattr(call, "input", {})
        input_str = str(tool_input)[:500]

        # 从工具调用中提取上下文信息
        if "config" in input_str.lower():
            memories.append(Memory(
                file=self._generate_filename(MemoryType.PROJECT_SCOPE),
                id=self._generate_id(input_str),
                type=MemoryType.PROJECT_SCOPE,
                content=f"Configuration: {input_str}",
                confidence=0.7
            ))

        # 从工具调用中提取决策
        if "selected" in input_str.lower() or "chose" in input_str.lower():
            memories.append(Memory(
                file=self._generate_filename(MemoryType.USER_SCOPE),
                id=self._generate_id(input_str),
                type=MemoryType.USER_SCOPE,
                content=f"Decision: {input_str}",
                confidence=0.8
            ))

        return memories

    def _has_context_changes(self, context: Dict[str, Any]) -> bool:
        """检查上下文是否有变化"""
        # 简化实现：检查是否有新信息
        return bool(
            context.get("new_decisions") or
            context.get("new_preferences") or
            context.get("context_updates")
        )

    def _extract_message_content(self, message: Any) -> str:
        """提取消息内容"""
        # 尝试不同类型的消息
        if hasattr(message, "content"):
            if isinstance(message.content, str):
                return message.content
            elif isinstance(message.content, list):
                return str(message.content)

        return str(message)

    def _is_decision(self, content: str) -> bool:
        """检查是否是决策"""
        content_lower = content.lower()
        return any(
            pattern in content_lower
            for pattern in self.config.decision_types
        )

    def _is_preference(self, content: str) -> bool:
        """检查是否是偏好"""
        content_lower = content.lower()
        return any(
            pattern in content_lower
            for pattern in self.config.preference_types
        )

    def _is_best_practice(self, content: str) -> bool:
        """检查是否是最佳实践"""
        content_lower = content.lower()
        return any(
            pattern in content_lower
            for pattern in self.config.best_practice_types
        )

    def _truncate_content(self, content: str) -> str:
        """截断内容"""
        if len(content) > self.config.max_memory_length:
            return content[:self.config.max_memory_length] + "..."
        return content

    def _generate_id(self, content: str) -> str:
        """生成ID"""
        import hashlib
        return hashlib.md5(content.encode()).hexdigest()[:16]

    def _generate_filename(self, memory_type: MemoryType) -> str:
        """生成文件名"""
        import hashlib
        import time
        timestamp = int(time.time())
        hash_suffix = hashlib.md5(str(timestamp).encode()).hexdigest()[:8]
        return f"{memory_type.value}_{timestamp}_{hash_suffix}.json"
