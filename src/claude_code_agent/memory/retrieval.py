"""Memory Retrieval 实现"""
import asyncio
from typing import List, Tuple, Dict, Any
from loguru import logger

from .manager import MemoryManager
from ..models.memory import Memory


class MemoryRetrievalResult:
    """记忆检索结果"""

    def __init__(
        self,
        memories: List[Memory],
        scores: List[float],
        total: int,
        query: str
    ):
        self.memories = memories
        self.scores = scores
        self.total = total
        self.query = query

    def get_top_k(self, k: int) -> List[Tuple[Memory, float]]:
        """获取Top K结果"""
        combined = list(zip(self.memories, self.scores))
        combined.sort(key=lambda x: x[1], reverse=True)
        return combined[:k]

    def get_average_score(self) -> float:
        """获取平均分数"""
        if not self.scores:
            return 0.0
        return sum(self.scores) / len(self.scores)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "query": self.query,
            "total": self.total,
            "average_score": self.get_average_score(),
            "top_memories": [
                {
                    "content": mem.content,
                    "score": score,
                    "memory_type": mem.type.value
                }
                for mem, score in self.get_top_k(5)
            ]
        }


class MemoryRetriever:
    """记忆检索器"""

    def __init__(self, memory_manager: MemoryManager):
        self.memory_manager = memory_manager

    async def search(
        self,
        query: str,
        limit: int = 10,
        memory_type: str = "all"
    ) -> MemoryRetrievalResult:
        """搜索记忆"""
        logger.info(f"🔍 Searching memories: {query[:50]}...")

        # 确定记忆类型
        type_filter = None
        if memory_type != "all":
            try:
                from ..models.memory import MemoryType
                type_filter = MemoryType(memory_type)
            except ValueError:
                pass

        # 获取所有记忆
        all_memories = self.memory_manager.get_memories(type_filter)

        # 简单搜索实现（实际应该使用向量检索或LLM评分）
        scored_memories = []

        for memory in all_memories:
            score = self._calculate_score(query, memory)
            if score > 0:
                scored_memories.append((memory, score))

        # 按分数排序
        scored_memories.sort(key=lambda x: x[1], reverse=True)

        # 返回结果
        result = MemoryRetrievalResult(
            memories=[m for m, _ in scored_memories],
            scores=[s for _, s in scored_memories],
            total=len(scored_memories),
            query=query
        )

        logger.info(f"✅ Found {result.total} relevant memories")
        return result

    async def get_relevant_for_task(
        self,
        task_description: str,
        limit: int = 10
    ) -> List[Memory]:
        """获取与任务相关的记忆"""
        logger.info(f"🎯 Retrieving relevant memories for task")

        # 提取任务关键词
        keywords = self._extract_keywords(task_description)

        # 搜索包含关键词的记忆
        relevant_memories = []

        for keyword in keywords:
            results = await self.search(keyword, limit=limit // len(keywords))

            # 添加到结果中，避免重复
            for memory, score in results.get_top_k(limit):
                if memory not in relevant_memories:
                    relevant_memories.append((memory, score))

        # 按分数排序
        relevant_memories.sort(key=lambda x: x[1], reverse=True)

        return [m for m, _ in relevant_memories[:limit]]

    async def get_context_for_agent(
        self,
        current_task: str,
        previous_decisions: List[str],
        limit: int = 10
    ) -> List[Memory]:
        """获取Agent上下文"""
        logger.info(f"📋 Getting context for agent")

        # 构建查询
        query = f"{current_task} {' '.join(previous_decisions)}"
        results = await self.search(query, limit=limit)

        return results.memories

    def _calculate_score(self, query: str, memory: Memory) -> float:
        """计算记忆分数"""
        # 简单的字符串匹配
        query_lower = query.lower()
        memory_lower = memory.content.lower()

        # 关键词匹配
        words = query_lower.split()
        matched_words = [w for w in words if w in memory_lower and len(w) > 2]

        if not matched_words:
            return 0.0

        # 分数基于匹配数量
        score = len(matched_words) / len(words)

        # 权重基于记忆类型
        if memory.type.value == "user_scope":
            score *= 1.2  # 用户偏好更重要
        elif memory.type.value == "project_scope":
            score *= 1.1  # 项目记忆次重要

        return min(score, 1.0)

    def _extract_keywords(self, text: str) -> List[str]:
        """提取关键词"""
        # 简化实现：提取文本中的有意义的词
        words = text.lower().split()
        keywords = []

        # 过滤常见停用词
        stop_words = {
            "the", "and", "for", "are", "but", "not", "you", "all",
            "can", "had", "her", "was", "one", "our", "out", "day",
            "get", "has", "him", "his", "how", "man", "new", "now",
            "old", "see", "two", "way", "who", "boy", "did", "its",
            "let", "put", "say", "she", "too", "use", "man", "may"
        }

        for word in words:
            if len(word) > 3 and word not in stop_words:
                keywords.append(word)

        return keywords[:10]  # 限制关键词数量
