"""Memory Compression 实现"""
import asyncio
from typing import Dict, List, Optional
from loguru import logger

from .manager import MemoryManager
from ..models.memory import Memory


class MemoryCompressor:
    """记忆压缩器"""

    def __init__(self, memory_manager: MemoryManager):
        self.memory_manager = memory_manager

    async def compress_memories(self, threshold: int = 50) -> int:
        """压缩记忆达到指定数量以下"""
        current_count = len(self.memory_manager.memories)

        if current_count <= threshold:
            logger.info(f"✅ Memory count is within limit: {current_count}/{threshold}")
            return 0

        logger.info(f"🔄 Compressing memories: {current_count} -> {threshold}")

        # 策略1：删除最旧的记忆
        oldest_memories = self._get_oldest_memories(current_count - threshold)

        # 策略2：压缩重复记忆
        duplicate_memories = self._find_duplicate_memories()

        # 执行删除
        deleted = 0
        deleted.extend(oldest_memories)
        deleted.extend(duplicate_memories)

        for memory in deleted:
            self.memory_manager.delete_memory(memory.id)

        logger.info(f"✅ Compressed {len(deleted)} memories")
        return len(deleted)

    async def summarize_category(
        self,
        category: str
    ) -> Optional[str]:
        """总结特定类别的记忆"""
        memories = self.memory_manager.get_memories_by_category(category)

        if not memories:
            return None

        # 简单总结：合并所有记忆内容
        summary = f"# {category} Summary\n\n"
        summary += f"Total memories: {len(memories)}\n\n"

        for i, memory in enumerate(memories, 1):
            summary += f"{i}. {memory.content[:200]}...\n"

        return summary

    async def create_digest(self) -> str:
        """创建记忆摘要"""
        memories = list(self.memory_manager.memories.values())

        if not memories:
            return "No memories available for digest."

        # 按类型分组
        by_type = self._group_by_type(memories)

        digest = "# Memory Digest\n\n"

        # 统计信息
        digest += f"**Total Memories**: {len(memories)}\n\n"

        # 按类型总结
        for mem_type, mems in by_type.items():
            digest += f"## {mem_type}\n"
            digest += f"- Count: {len(mems)}\n"
            digest += f"- Last updated: {mems[-1].timestamp}\n\n"

        # 最近记忆
        recent = self.memory_manager.get_top_k(5)
        if recent:
            digest += "## Recent Memories\n\n"
            for memory in recent:
                digest += f"- {memory.content[:150]}...\n"

        return digest

    async def deduplicate_memories(self, threshold: float = 0.9) -> int:
        """去重记忆"""
        duplicates = self._find_duplicate_memories()

        deleted_count = 0
        for memory in duplicates:
            if self.memory_manager.delete_memory(memory.id):
                deleted_count += 1

        logger.info(f"✅ Removed {deleted_count} duplicate memories")
        return deleted_count

    async def archive_old_memories(
        self,
        days_old: int = 30
    ) -> int:
        """归档旧记忆"""
        from datetime import datetime

        current_time = asyncio.get_event_loop().time()
        cutoff_time = current_time - (days_old * 24 * 60 * 60)

        old_memories = [
            memory for memory in self.memory_manager.memories.values()
            if memory.timestamp < cutoff_time
        ]

        deleted_count = 0
        for memory in old_memories:
            if self.memory_manager.delete_memory(memory.id):
                deleted_count += 1

        logger.info(f"✅ Archived {deleted_count} memories older than {days_old} days")
        return deleted_count

    def _get_oldest_memories(self, count: int) -> List[Memory]:
        """获取最旧的N条记忆"""
        memories = list(self.memory_manager.memories.values())
        memories.sort(key=lambda m: m.timestamp)
        return memories[:count]

    def _find_duplicate_memories(self) -> List[Memory]:
        """查找重复记忆"""
        memories = list(self.memory_manager.memories.values())
        duplicates = []

        # 简单实现：比较内容相似度
        seen = {}

        for memory in memories:
            content = memory.content.lower()

            if content in seen:
                duplicates.append(seen[content])
                duplicates.append(memory)
            else:
                seen[content] = memory

        return duplicates

    def _group_by_type(
        self,
        memories: List[Memory]
    ) -> Dict[str, List[Memory]]:
        """按类型分组记忆"""
        by_type = {}

        for memory in memories:
            mem_type = memory.type.value
            if mem_type not in by_type:
                by_type[mem_type] = []
            by_type[mem_type].append(memory)

        return by_type

    async def generate_context_summary(
        self,
        category: str,
        limit: int = 20
    ) -> str:
        """生成上下文摘要"""
        memories = self.memory_manager.get_memories_by_category(category)

        if not memories:
            return f"No {category} memories available."

        summary_parts = []

        # 提取关键信息
        for memory in memories[-limit:]:
            content = memory.content

            # 尝试提取结构化信息
            if "decision" in content.lower():
                summary_parts.append(f"DECISION: {content[:200]}")
            elif "preference" in content.lower():
                summary_parts.append(f"PREFERENCE: {content[:200]}")
            elif "rule" in content.lower():
                summary_parts.append(f"RULE: {content[:200]}")
            elif "context" in content.lower():
                summary_parts.append(f"CONTEXT: {content[:200]}")

        return "\n".join(summary_parts) if summary_parts else f"{category} Context"
