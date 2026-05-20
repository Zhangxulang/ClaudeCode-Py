"""Memory 相关类型定义"""
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
from datetime import datetime
from enum import Enum

from .message import Message


class MemoryType(str, Enum):
    """记忆类型"""
    USER_SCOPE = "user"  # 用户范围
    PROJECT_SCOPE = "project"  # 项目范围
    LOCAL_SCOPE = "local"  # 会话范围
    TEAM_SCOPE = "team"  # 团队范围


class MemoryFile(BaseModel):
    """Memory 文件"""
    path: str = Field(description="文件路径")
    content: str = Field(description="文件内容")
    type: MemoryType = Field(description="Memory 类型")
    created_at: datetime = Field(default_factory=datetime.now, description="创建时间")
    updated_at: datetime = Field(default_factory=datetime.now, description="更新时间")
    tags: List[str] = Field(default_factory=list, description="标签")
    size_bytes: int = Field(default=0, description="文件大小")

    def to_dict(self) -> dict:
        """转换为字典"""
        return self.model_dump()


class Memory(BaseModel):
    """Memory"""
    id: Optional[str] = Field(default=None, description="记忆ID")
    file: str = Field(description="文件名")
    content: str = Field(description="内容")
    type: MemoryType = Field(description="类型")
    tags: List[str] = Field(default_factory=list, description="标签")
    relevance_score: float = Field(default=0.0, ge=0.0, le=1.0, description="相关性分数")
    created_at: datetime = Field(default_factory=datetime.now, description="创建时间")

    @property
    def path(self) -> str:
        """获取路径"""
        from claude_code_agent.config.settings import get_settings
        base_dir = get_settings().auto_memory_dir
        return f"{base_dir}/{self.file}"


class MemorySummary(BaseModel):
    """Memory 摘要"""
    text: str = Field(description="摘要文本")
    type: MemoryType = Field(description="记忆类型")
    confidence: float = Field(default=0.8, ge=0.0, le=1.0, description="置信度")
    length: int = Field(default=0, description="长度")

    @classmethod
    def from_messages(
        cls,
        messages: List[Message],
        memory_type: MemoryType
    ) -> "MemorySummary":
        """从消息创建摘要"""
        # 简化版：直接返回消息内容
        summary_text = ""
        for msg in messages:
            if hasattr(msg, 'content'):
                content = msg.content if isinstance(msg.content, str) else str(msg.content)
                summary_text += content + " "

        return cls(
            text=summary_text.strip(),
            type=memory_type,
            confidence=0.8,
            length=len(summary_text.strip())
        )


# Memory 检索结果
class MemoryRetrievalResult(BaseModel):
    """Memory 检索结果"""
    memories: List[MemoryFile] = Field(default_factory=list, description="相关记忆")
    total_count: int = Field(default=0, description="总数")
    retrieved_count: int = Field(default=0, description="检索数量")
    query: str = Field(default="", description="检索查询")
    execution_time_ms: int = Field(default=0, description="执行时间（毫秒）")

    @property
    def has_memories(self) -> bool:
        """是否有记忆"""
        return len(self.memories) > 0

    def get_top_k(self, k: int) -> List[MemoryFile]:
        """获取前 K 个记忆"""
        return sorted(self.memories, key=lambda m: m.relevance_score, reverse=True)[:k]

    def to_dict(self) -> dict:
        """转换为字典"""
        return self.model_dump()
