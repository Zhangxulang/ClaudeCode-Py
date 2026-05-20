"""消息类型定义"""
from enum import Enum
from typing import Any, List, Optional, Union
from datetime import datetime
from uuid import uuid4


class ContentType(str, Enum):
    """内容类型"""
    TEXT = "text"
    TOOL_USE = "tool_use"
    TOOL_RESULT = "tool_result"
    IMAGE = "image"


class ContentBlock:
    """内容块基类"""
    def __init__(self, content_type: ContentType):
        self.type = content_type

    def to_dict(self) -> dict:
        """转换为字典"""
        return self.__dict__


class TextContent(ContentBlock):
    """文本内容"""
    def __init__(self, text: str = ""):
        super().__init__(ContentType.TEXT)
        self.text = text

    def to_dict(self) -> dict:
        return {"type": self.type, "text": self.text}


class ToolUseBlock:
    """工具调用块"""
    def __init__(
        self,
        tool_use_id: Optional[str] = None,
        name: Optional[str] = None,
        input: Optional[dict] = None
    ):
        self.type = ContentType.TOOL_USE
        self.id = tool_use_id or f"toolu_{uuid4().hex}"
        self.name = name or ""
        self.input = input or {}

    @classmethod
    def create(cls, name: str, input_data: dict) -> "ToolUseBlock":
        """创建工具调用块"""
        return cls(
            id=f"toolu_{uuid4().hex}",
            name=name,
            input=input_data
        )

    def to_dict(self) -> dict:
        return {
            "type": self.type,
            "id": self.id,
            "name": self.name,
            "input": self.input
        }


class ToolResultBlock:
    """工具结果块"""
    def __init__(
        self,
        tool_use_id: str,
        content: Any = None,
        is_error: bool = False,
        metadata: Optional[dict] = None
    ):
        self.type = ContentType.TOOL_RESULT
        self.tool_use_id = tool_use_id
        self.content = content
        self.is_error = is_error
        self.metadata = metadata or {}

    @classmethod
    def create(cls, tool_use_id: str, content: Any, is_error: bool = False) -> "ToolResultBlock":
        """创建工具结果块"""
        return cls(
            tool_use_id=tool_use_id,
            content=content,
            is_error=is_error
        )

    def to_dict(self) -> dict:
        return {
            "type": self.type,
            "tool_use_id": self.tool_use_id,
            "content": self.content,
            "is_error": self.is_error
        }


class UserMessage:
    """用户消息"""
    def __init__(
        self,
        content: Union[str, List[ContentBlock], dict],
        source_tool_use_id: Optional[str] = None,
        metadata: Optional[dict] = None
    ):
        self.type = "user"
        self.content = content
        self.uuid = uuid4().hex
        self.source_tool_use_id = source_tool_use_id
        self.metadata = metadata or {}

    def to_dict(self) -> dict:
        """转换为字典"""
        if isinstance(self.content, str):
            content = self.content
        elif isinstance(self.content, list):
            content = [c.to_dict() if isinstance(c, ContentBlock) else c for c in self.content]
        else:
            content = str(self.content)

        return {
            "type": self.type,
            "content": content,
            "uuid": self.uuid,
            "metadata": self.metadata,
        }

    @classmethod
    def create(cls, content: str) -> "UserMessage":
        """创建用户消息"""
        return cls(content=content)

    @classmethod
    def from_dict(cls, data: dict) -> "UserMessage":
        """从字典创建消息"""
        return cls(**data)


class AssistantMessage:
    """助手消息"""
    def __init__(
        self,
        content: Union[str, List[ContentBlock]],
        source_tool_use_id: Optional[str] = None,
        metadata: Optional[dict] = None
    ):
        self.type = "assistant"
        self.message = {"role": "assistant", "content": content}
        self.uuid = uuid4().hex
        self.source_tool_use_id = source_tool_use_id
        self.metadata = metadata or {}

    @property
    def content(self) -> Union[str, List[ContentBlock]]:
        """获取内容"""
        return self.message.get("content", "")

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "type": self.type,
            "message": self.message,
            "uuid": self.uuid,
            "metadata": self.metadata,
        }

    @classmethod
    def create(cls, content: Union[str, List[ContentBlock]]) -> "AssistantMessage":
        """创建助手消息"""
        return cls(content=content)


class SystemMessage:
    """系统消息"""
    def __init__(self, content: str):
        self.type = "system"
        self.content = content
        self.uuid = uuid4().hex

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "type": self.type,
            "content": self.content,
            "uuid": self.uuid,
        }

    @classmethod
    def create(cls, content: str) -> "SystemMessage":
        """创建系统消息"""
        return cls(content=content)


class Message:
    """消息基类"""
    pass


# 别名
UserMessageType = UserMessage
AssistantMessageType = AssistantMessage
SystemMessageType = SystemMessage
ContentBlockType = ContentBlock
TextContentType = TextContent
ToolUseBlockType = ToolUseBlock
ToolResultBlockType = ToolResultBlock
