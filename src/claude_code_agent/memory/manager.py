"""Memory Manager 实现"""
import json
import os
from typing import Any, Dict, List, Optional, Tuple
from pathlib import Path
from dataclasses import dataclass, field, asdict
from loguru import logger

from ..models.memory import Memory, MemoryType, MemorySummary


@dataclass
class MemoryConfig:
    """记忆配置"""
    memory_type: MemoryType = MemoryType.USER_SCOPE
    storage_dir: str = ".claude/memory"
    max_memories: int = 100
    summary_limit: int = 20
    compression_threshold: int = 50


class MemoryManager:
    """记忆管理器"""

    def __init__(self, config: Optional[MemoryConfig] = None):
        self.config = config or MemoryConfig()
        self.memories: Dict[str, Memory] = {}
        self.summary: Optional[MemorySummary] = None
        self.storage_path: Optional[Path] = None

        # 初始化存储目录
        self._init_storage()

    def _init_storage(self) -> None:
        """初始化存储目录"""
        self.storage_path = Path(self.config.storage_dir)
        self.storage_path.mkdir(parents=True, exist_ok=True)

        # 创建不同类型的记忆目录
        for mem_type in MemoryType:
            type_path = self.storage_path / mem_type.value
            type_path.mkdir(exist_ok=True)

        logger.info(f"✅ Memory storage initialized at {self.storage_path}")

    def add_memory(self, memory: Memory) -> bool:
        """添加记忆"""
        try:
            # 生成记忆ID
            memory_id = self._generate_memory_id(memory)

            # 检查是否已存在
            if memory_id in self.memories:
                logger.debug(f"⏭️  Memory already exists: {memory_id}")
                return False

            # 添加记忆
            self.memories[memory_id] = memory
            logger.debug(f"✅ Added memory: {memory_id}")

            # 如果达到最大数量，进行压缩
            if len(self.memories) >= self.config.max_memories:
                self._compress_memories()

            # 保存到存储
            self._save_memory(memory)

            return True

        except Exception as e:
            logger.error(f"❌ Failed to add memory: {e}")
            return False

    def add_memories(self, memories: List[Memory]) -> int:
        """批量添加记忆"""
        added_count = 0
        for memory in memories:
            if self.add_memory(memory):
                added_count += 1
        return added_count

    def get_memory(self, memory_id: str) -> Optional[Memory]:
        """获取记忆"""
        return self.memories.get(memory_id)

    def get_memories(
        self,
        memory_type: Optional[MemoryType] = None
    ) -> List[Memory]:
        """获取记忆列表"""
        if memory_type:
            return [
                m for m in self.memories.values()
                if m.type == memory_type
            ]
        return list(self.memories.values())

    def search_memories(
        self,
        query: str,
        limit: int = 10
    ) -> List[Tuple[Memory, float]]:
        """搜索记忆"""
        results = []

        # 简单搜索：包含查询关键词
        query_lower = query.lower()

        for memory in self.memories.values():
            content = memory.content.lower()
            if query_lower in content:
                # 计算相似度（简单字符串包含）
                similarity = len(query) / len(content) if content else 0
                results.append((memory, similarity))

        # 按相似度排序
        results.sort(key=lambda x: x[1], reverse=True)

        return results[:limit]

    def update_memory(self, memory_id: str, updates: Dict[str, Any]) -> bool:
        """更新记忆"""
        memory = self.memories.get(memory_id)
        if not memory:
            logger.warning(f"⚠️  Memory not found: {memory_id}")
            return False

        try:
            for key, value in updates.items():
                if hasattr(memory, key):
                    setattr(memory, key, value)

            logger.debug(f"✅ Updated memory: {memory_id}")
            self._save_memory(memory)
            return True

        except Exception as e:
            logger.error(f"❌ Failed to update memory: {e}")
            return False

    def delete_memory(self, memory_id: str) -> bool:
        """删除记忆"""
        if memory_id not in self.memories:
            return False

        try:
            del self.memories[memory_id]
            logger.debug(f"🗑️  Deleted memory: {memory_id}")
            return True

        except Exception as e:
            logger.error(f"❌ Failed to delete memory: {e}")
            return False

    def get_summary(self) -> MemorySummary:
        """获取记忆摘要"""
        if self.summary:
            return self.summary

        # 创建摘要
        memories_by_type = {}
        total_memories = len(self.memories)

        for memory in self.memories.values():
            mem_type = memory.type.value
            if mem_type not in memories_by_type:
                memories_by_type[mem_type] = 0
            memories_by_type[mem_type] += 1

        self.summary = MemorySummary(
            total_memories=total_memories,
            memories_by_type=memories_by_type,
            most_recent=self._get_most_recent()
        )

        logger.info(f"✅ Memory summary created: {total_memories} total memories")
        return self.summary

    def get_top_k(
        self,
        k: int = 10
    ) -> List[Memory]:
        """获取最近的 K 条记忆"""
        return sorted(
            self.memories.values(),
            key=lambda m: m.timestamp,
            reverse=True
        )[:k]

    def clear_memory(self, memory_type: Optional[MemoryType] = None) -> int:
        """清除记忆"""
        if memory_type:
            count = len([m for m in self.memories.values() if m.type == memory_type])
            for memory in self.memories.values():
                if memory.type == memory_type:
                    del self.memories[memory.id]
        else:
            count = len(self.memories)
            self.memories.clear()

        logger.info(f"🗑️  Cleared {count} memory(ies)")
        return count

    def load_from_file(self, memory_id: str) -> bool:
        """从文件加载记忆"""
        if not self.storage_path:
            return False

        file_path = self.storage_path / memory_id
        if not file_path.exists():
            return False

        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                memory = Memory.from_dict(data)
                self.memories[memory_id] = memory
                logger.debug(f"✅ Loaded memory: {memory_id}")
                return True

        except Exception as e:
            logger.error(f"❌ Failed to load memory: {e}")
            return False

    def save_to_file(self, memory: Memory) -> bool:
        """保存记忆到文件"""
        if not self.storage_path:
            return False

        file_path = self.storage_path / memory.id
        try:
            # 将 datetime 转换为字符串以便 JSON 序列化
            data = memory.model_dump()
            if 'created_at' in data and data['created_at']:
                from datetime import datetime
                data['created_at'] = data['created_at'].isoformat()

            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            return True

        except Exception as e:
            logger.error(f"❌ Failed to save memory: {e}")
            return False

    def _generate_memory_id(self, memory: Memory) -> str:
        """生成记忆ID"""
        import hashlib

        content = memory.content[:100]  # 使用内容的前100个字符
        timestamp = memory.created_at.strftime("%Y%m%d")  # 使用日期部分
        mem_type = memory.type.value

        id_string = f"{mem_type}_{timestamp}_{hashlib.md5(content.encode()).hexdigest()[:8]}"
        return id_string.replace("/", "_").replace("\\", "_")

    def _compress_memories(self) -> None:
        """压缩记忆"""
        logger.info(f"🔄 Compressing memories: {len(self.memories)}/{self.config.max_memories}")

        # 简单压缩：删除最旧的50%
        memories = sorted(
            self.memories.values(),
            key=lambda m: m.timestamp
        )

        memories_to_keep = memories[-(self.config.max_memories // 2):]
        self.memories = {m.id: m for m in memories_to_keep}

        logger.info(f"✅ Memory compressed: {len(self.memories)} remaining")

    def _get_most_recent(self) -> Optional[Memory]:
        """获取最新的记忆"""
        if not self.memories:
            return None

        return max(
            self.memories.values(),
            key=lambda m: m.timestamp
        )

    def _save_memory(self, memory: Memory) -> None:
        """保存记忆"""
        self.save_to_file(memory)
