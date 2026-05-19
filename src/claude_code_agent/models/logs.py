"""日志相关类型定义"""
from typing import Any, Dict, Set, Callable, Protocol, Optional, List, runtime_checkable
from pydantic import BaseModel,Field
from pydantic import BaseModel, Field
from datetime import datetime
from enum import Enum

from .message import Message


class LogLevel(str, Enum):
    """日志级别"""
    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class LogEntry(BaseModel):
    """日志条目"""
    timestamp: datetime = Field(default_factory=datetime.now, description="时间戳")
    level: LogLevel = Field(description="日志级别")
    logger: str = Field(description="日志器名称")
    message: str = Field(description="日志消息")
    extra: Dict[str, Any] = Field(default_factory=dict, description="额外信息")
    exception: Optional[str] = Field(default=None, description="异常信息")

    def to_dict(self) -> dict:
        """转换为字典"""
        return self.model_dump()

    def to_json(self) -> str:
        """转换为 JSON 字符串"""
        import json
        return json.dumps(self.to_dict(), default=str)


class Session(BaseModel):
    """会话"""
    id: str = Field(default_factory=lambda: __import__('uuid').uuid4().hex, description="会话ID")
    name: Optional[str] = Field(default=None, description="会话名称")
    started_at: datetime = Field(default_factory=datetime.now, description="开始时间")
    ended_at: Optional[datetime] = Field(default=None, description="结束时间")
    messages: List[Any] = Field(default_factory=list, description="消息列表")
    tools_used: List[str] = Field(default_factory=list, description="使用的工具列表")
    tokens_used: Dict[str, int] = Field(default_factory=dict, description="Token 使用量")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="元数据")
    status: str = Field(default="active", description="会话状态")

    @property
    def duration(self) -> Optional[float]:
        """会话时长（秒）"""
        if self.ended_at:
            return (self.ended_at - self.started_at).total_seconds()
        return None

    @property
    def message_count(self) -> int:
        """消息数量"""
        return len(self.messages)

    @property
    def tool_call_count(self) -> int:
        """工具调用数量"""
        return sum(len(msg.get('tool_calls', [])) for msg in self.messages)

    def complete(self, **kwargs) -> None:
        """完成会话"""
        self.status = "completed"
        self.ended_at = datetime.now()
        self.metadata.update(kwargs)

    def add_message(self, message: Any) -> None:
        """添加消息"""
        self.messages.append(message)
        # 添加到工具列表
        if hasattr(message, 'type') and message.type == "assistant":
            content = message.message.get('content', [])
            if isinstance(content, list):
                for block in content:
                    if hasattr(block, 'type') and block.type.value == 'tool_use':
                        if hasattr(block, 'name'):
                            self.tools_used.append(block.name)

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "id": self.id,
            "name": self.name,
            "started_at": self.started_at.isoformat(),
            "ended_at": self.ended_at.isoformat() if self.ended_at else None,
            "message_count": self.message_count,
            "tool_call_count": self.tool_call_count,
            "tokens_used": self.tokens_used,
            "metadata": self.metadata,
            "status": self.status,
        }


class TranscriptMessage(BaseModel):
    """会话记录消息"""
    type: str = Field(description="消息类型")
    content: Any = Field(description="消息内容")
    uuid: Optional[str] = Field(default=None, description="消息UUID")
    timestamp: datetime = Field(default_factory=datetime.now, description="时间戳")
    tool_calls: List[Dict[str, Any]] = Field(default_factory=list, description="工具调用")
    parent_uuid: Optional[str] = Field(default=None, description="父消息UUID")

    @classmethod
    def from_message(cls, message: Any) -> "TranscriptMessage":
        """从消息创建记录"""
        if hasattr(message, 'uuid'):
            return cls(
                type=message.type,
                content=message.content if hasattr(message, 'content') else str(message),
                uuid=message.uuid,
                tool_calls=message.get('tool_calls', [])
            )
        return cls(type=message.type, content=str(message))

    def to_dict(self) -> dict:
        """转换为字典"""
        return self.model_dump()


class Transcript(BaseModel):
    """会话记录"""
    session_id: str = Field(description="会话ID")
    messages: List[TranscriptMessage] = Field(default_factory=list, description="消息列表")
    created_at: datetime = Field(default_factory=datetime.now, description="创建时间")
    updated_at: datetime = Field(default_factory=datetime.now, description="更新时间")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="元数据")

    @property
    def message_count(self) -> int:
        """消息数量"""
        return len(self.messages)

    @property
    def tool_call_count(self) -> int:
        """工具调用数量"""
        return sum(len(msg.tool_calls) for msg in self.messages)

    def add_message(self, message: Any, parent_uuid: Optional[str] = None) -> None:
        """添加消息"""
        transcript_msg = TranscriptMessage.from_message(message)
        transcript_msg.parent_uuid = parent_uuid
        self.messages.append(transcript_msg)
        self.updated_at = datetime.now()

    def add_tool_call(
        self,
        tool_name: str,
        tool_input: dict,
        tool_result: Any = None,
        parent_uuid: Optional[str] = None
    ) -> None:
        """添加工具调用记录"""
        tool_call = {
            "name": tool_name,
            "input": tool_input,
            "result": tool_result,
            "timestamp": datetime.now().isoformat()
        }
        self.add_message(
            message={"type": "assistant", "content": f"Tool call: {tool_name}", "tool_calls": [tool_call]},
            parent_uuid=parent_uuid
        )

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "session_id": self.session_id,
            "messages": [msg.to_dict() for msg in self.messages],
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "metadata": self.metadata,
        }

    def save_to_file(self, file_path: str) -> None:
        """保存到文件"""
        import json
        from pathlib import Path

        Path(file_path).parent.mkdir(parents=True, exist_ok=True)

        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(self.to_dict(), f, indent=2, ensure_ascii=False)

    @classmethod
    def load_from_file(cls, file_path: str) -> "Transcript":
        """从文件加载"""
        import json
        from pathlib import Path

        Path(file_path).parent.mkdir(parents=True, exist_ok=True)

        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        transcript = cls(
            session_id=data["session_id"],
            created_at=datetime.fromisoformat(data["created_at"]),
            updated_at=datetime.fromisoformat(data["updated_at"])
        )

        transcript.metadata = data.get("metadata", {})

        for msg_data in data["messages"]:
            msg = TranscriptMessage(
                type=msg_data["type"],
                content=msg_data["content"],
                uuid=msg_data.get("uuid"),
                timestamp=datetime.fromisoformat(msg_data["timestamp"])
            )
            msg.tool_calls = msg_data.get("tool_calls", [])
            msg.parent_uuid = msg_data.get("parent_uuid")
            transcript.messages.append(msg)

        return transcript
