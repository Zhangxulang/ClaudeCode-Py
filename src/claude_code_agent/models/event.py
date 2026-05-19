"""事件相关类型定义"""
from typing import Any, Optional, Dict
from pydantic import BaseModel, Field
from enum import Enum

from .tool import ToolResult


class EventType(str, Enum):
    """事件类型"""
    TEXT = "text"
    TOOL_USE = "tool_use"
    TOOL_RESULT = "tool_result"
    TOOL_PROGRESS = "tool_progress"
    MESSAGE_START = "message_start"
    MESSAGE_COMPLETE = "message_complete"
    STREAM_COMPLETE = "stream_complete"
    ERROR = "error"
    USAGE = "usage"


class StreamEvent(BaseModel):
    """流事件"""
    type: EventType = Field(description="事件类型")
    text: Optional[str] = Field(default=None, description="文本内容")
    tool_use_id: Optional[str] = Field(default=None, description="工具调用ID")
    tool_name: Optional[str] = Field(default=None, description="工具名称")
    tool_result: Optional[Any] = Field(default=None, description="工具结果")
    progress: Optional[float] = Field(default=None, description="进度百分比")
    usage: Optional[Dict[str, int]] = Field(default=None, description="Token 使用情况")
    error: Optional[str] = Field(default=None, description="错误信息")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="元数据")
    timestamp: float = Field(default_factory=lambda: __import__('time').time(), description="时间戳")

    @classmethod
    def text(cls, text: str, **kwargs) -> "StreamEvent":
        """文本事件"""
        return cls(type=EventType.TEXT, text=text, **kwargs)

    @classmethod
    def tool_use(
        cls,
        tool_use_id: str,
        tool_name: str,
        input_data: dict
    ) -> "StreamEvent":
        """工具调用事件"""
        return cls(
            type=EventType.TOOL_USE,
            tool_use_id=tool_use_id,
            tool_name=tool_name,
            tool_result={"type": "tool_use", "input": input_data}
        )

    @classmethod
    def tool_result(
        cls,
        tool_use_id: str,
        result: Any
    ) -> "StreamEvent":
        """工具结果事件"""
        return cls(
            type=EventType.TOOL_RESULT,
            tool_use_id=tool_use_id,
            tool_result=result
        )

    @classmethod
    def progress(cls, progress: float, **kwargs) -> "StreamEvent":
        """进度事件"""
        return cls(
            type=EventType.TOOL_PROGRESS,
            progress=progress,
            **kwargs
        )

    @classmethod
    def stream_complete(cls) -> "StreamEvent":
        """流完成事件"""
        return cls(type=EventType.STREAM_COMPLETE)

    @classmethod
    def error(cls, error: str, **kwargs) -> "StreamEvent":
        """错误事件"""
        return cls(type=EventType.ERROR, error=error, **kwargs)

    @classmethod
    def usage(cls, input_tokens: int, output_tokens: int) -> "StreamEvent":
        """Token 使用事件"""
        return cls(
            type=EventType.USAGE,
            usage={"input_tokens": input_tokens, "output_tokens": output_tokens}
        )

    def __repr__(self) -> str:
        return f"StreamEvent(type={self.type.value}, tool_name={self.tool_name})"
