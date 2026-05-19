"""Memory Extractor 服务"""
import asyncio
from typing import Any, Dict, List, Optional
from loguru import logger

from ..models.message import Message
from ..models.memory import Memory, MemoryType
from ..memory.auto_memory import AutoMemory


class MemoryExtractor:
    """记忆提取器服务"""

    def __init__(self):
        self.auto_memory = AutoMemory()

    async def extract_from_messages(
        self,
        messages: List[Message],
        context: Optional[Dict[str, Any]] = None
    ) -> List[Memory]:
        """从消息中提取记忆"""
        logger.info(f"🔍 Extracting memories from {len(messages)} messages")

        memories = await self.auto_memory.extract_from_messages(
            messages,
            context
        )

        logger.info(f"✅ Extracted {len(memories)} memories")
        return memories

    async def extract_from_conversation(
        self,
        conversation: List[Dict[str, str]]
    ) -> List[Memory]:
        """从对话中提取记忆"""
        logger.info(f"🔍 Extracting memories from conversation")

        # 转换对话为消息格式
        messages = []
        for msg in conversation:
            msg_type = msg.get("type", "user").lower()
            content = msg.get("content", "")

            if msg_type == "user":
                messages.append(Message(type="user", content=content))
            elif msg_type == "assistant":
                messages.append(Message(type="assistant", content=content))

        return await self.extract_from_messages(messages)

    async def extract_decisions(
        self,
        conversation: List[Dict[str, str]]
    ) -> List[Memory]:
        """提取决策"""
        logger.info(f"🔍 Extracting decisions from conversation")

        memories = await self.extract_from_conversation(conversation)

        # 筛选决策类型记忆
        decisions = [
            memory for memory in memories
            if memory.type == MemoryType.USER_SCOPE
        ]

        return decisions

    async def extract_preferences(
        self,
        conversation: List[Dict[str, str]]
    ) -> List[Memory]:
        """提取偏好"""
        logger.info(f"🔍 Extracting preferences from conversation")

        memories = await self.extract_from_conversation(conversation)

        # 筛选偏好类型记忆
        preferences = [
            memory for memory in memories
            if memory.type == MemoryType.USER_SCOPE
        ]

        return preferences

    async def extract_context(
        self,
        conversation: List[Dict[str, str]]
    ) -> List[Memory]:
        """提取上下文"""
        logger.info(f"🔍 Extracting context from conversation")

        memories = await self.extract_from_conversation(conversation)

        # 筛选项目作用域记忆
        context = [
            memory for memory in memories
            if memory.type == MemoryType.PROJECT_SCOPE
        ]

        return context

    async def get_relevant_for_current_task(
        self,
        current_task: str,
        conversation: List[Dict[str, str]]
    ) -> List[Memory]:
        """获取与当前任务相关的记忆"""
        logger.info(f"🎯 Getting relevant memories for: {current_task[:50]}...")

        # 提取记忆
        memories = await self.extract_from_conversation(conversation)

        # 简单相关度计算
        relevant_memories = []

        task_lower = current_task.lower()

        for memory in memories:
            content_lower = memory.content.lower()

            # 检查是否与任务相关
            if any(keyword in content_lower for keyword in task_lower.split()):
                # 计算相关度分数
                score = len([word for word in task_lower.split() if word in content_lower])
                relevant_memories.append((memory, score))

        # 按分数排序
        relevant_memories.sort(key=lambda x: x[1], reverse=True)

        # 返回Top K
        top_k = relevant_memories[:5] if relevant_memories else []
        return [memory for memory, _ in top_k]

    async def summarize_conversation(
        self,
        conversation: List[Dict[str, str]]
    ) -> Dict[str, Any]:
        """总结对话"""
        logger.info(f"📊 Summarizing conversation")

        # 提取记忆
        memories = await self.extract_from_conversation(conversation)

        # 按类型统计
        summary = {
            "total_memories": len(memories),
            "decisions": 0,
            "preferences": 0,
            "context": 0,
            "best_practices": 0
        }

        for memory in memories:
            if memory.type == MemoryType.USER_SCOPE:
                summary["decisions"] += 1
            elif memory.type == MemoryType.PROJECT_SCOPE:
                summary["context"] += 1

        # 提取关键信息
        key_decisions = [
            memory.content[:200]
            for memory in memories
            if memory.type == MemoryType.USER_SCOPE
        ][:5]

        summary["key_decisions"] = key_decisions

        return summary
