"""工具相关类型定义"""
from typing import Any, Callable, Dict, List, Protocol, runtime_checkable, Optional, Union, Callable, abstractmethod
from pydantic import BaseModel, Field
from enum import Enum
from datetime import datetime

# Use string forward references to avoid circular import
ContentBlock: Any
ToolUseBlock: Any
ToolResultBlock: Any


class ToolExecutionStatus(str, Enum):
    """工具执行状态"""
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMEOUT = "timeout"


class ToolProgress(BaseModel):
    """工具进度"""
    status: ToolExecutionStatus = Field(default=ToolExecutionStatus.RUNNING, description="执行状态")
    message: str = Field(default="", description="进度消息")
    percentage: float = Field(default=0.0, ge=0.0, le=100.0, description="完成百分比")
    timestamp: datetime = Field(default_factory=datetime.now, description="时间戳")

    def to_dict(self) -> dict:
        """转换为字典"""
        return self.model_dump()


class ToolResult:
    """工具结果"""
    def __init__(
        self,
        success: bool = True,
        content: Union[str, List["ContentBlock"]] = "",
        metadata: Optional[Dict[str, Any]] = None,
        error_message: Optional[str] = None,
        exit_code: Optional[int] = None,
        duration_ms: Optional[int] = None
    ):
        self.success = success
        self.content = content
        self.metadata = metadata or {}
        self.error_message = error_message
        self.exit_code = exit_code
        self.duration_ms = duration_ms

    def to_dict(self) -> dict:
        """转换为字典"""
        return self.model_dump()

    @classmethod
    def success(cls, content: Union[str, List["ContentBlock"]], **kwargs) -> "ToolResult":
        """创建成功结果"""
        return cls(success=True, content=content, **kwargs)

    @classmethod
    def failure(cls, error_message: str, **kwargs) -> "ToolResult":
        """创建失败结果"""
        return cls(success=False, error_message=error_message, **kwargs)

    def __repr__(self) -> str:
        status = "✅" if self.success else "❌"
        content_preview = str(self.content)[:50] + "..." if len(str(self.content)) > 50 else str(self.content)
        return f"{status} ToolResult(success={self.success}, content={content_preview})"


class ToolExecutionContext:
    """工具执行上下文"""
    def __init__(
        self,
        model: str = "claude-sonnet-4",
        cwd: str = "/",
        permission_context: Optional[Any] = None,
        messages: Optional[List[Any]] = None,
        abort_signal: Optional[Any] = None,
        tool_use_id: Optional[str] = None,
        on_progress: Optional[Callable[[ToolProgress], None]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ):
        self.model = model
        self.cwd = cwd
        self.permission_context = permission_context
        self.messages = messages or []
        self.abort_signal = abort_signal
        self.tool_use_id = tool_use_id
        self.on_progress = on_progress
        self.metadata = metadata or {}

    def get_message_by_uuid(self, uuid: str) -> Optional[Any]:
        """通过UUID获取消息"""
        for msg in reversed(self.messages):
            if hasattr(msg, 'uuid') and msg.uuid == uuid:
                return msg
        return None

    def get_tool_result_by_id(self, tool_use_id: str) -> Optional[Any]:
        """通过工具调用ID获取工具结果"""
        for msg in reversed(self.messages):
            if hasattr(msg, 'type') and msg.type == "assistant":
                content = msg.message.get("content", [])
                if isinstance(content, list):
                    for block in content:
                        if isinstance(block, ToolResultBlock) and block.tool_use_id == tool_use_id:
                            return block.content
        return None

    def add_message(self, message: Any) -> None:
        """添加消息到历史"""
        self.messages.append(message)

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "model": self.model,
            "cwd": self.cwd,
            "messages_count": len(self.messages),
            "tool_use_id": self.tool_use_id,
            "metadata": self.metadata,
        }


class ToolCall:
    """工具调用"""
    def __init__(
        self,
        id: str,
        name: str,
        input: Optional[Dict[str, Any]] = None
    ):
        self.id = id
        self.name = name
        self.input = input or {}

    def to_tool_use_block(self) -> "ToolUseBlock":
        """转换为工具使用块"""
        return ToolUseBlock(
            id=self.id,
            name=self.name,
            input=self.input
        )

    @classmethod
    def from_dict(cls, data: dict) -> "ToolCall":
        """从字典创建工具调用"""
        return cls(**data)

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "id": self.id,
            "name": self.name,
            "input": self.input
        }


# Tool 接口定义（使用 Protocol 实现鸭子类型）
@runtime_checkable
class Tool(Protocol):
    """工具接口"""

    @property
    def name(self) -> str:
        """工具名称"""
        ...

    @property
    def description(self) -> str:
        """工具描述"""
        ...

    @property
    def input_json_schema(self) -> Optional[dict]:
        """输入Schema（JSON格式）"""
        ...

    @property
    def input_zod_schema(self) -> Optional[Any]:
        """输入Schema（Zod格式）"""
        ...

    @property
    def strict(self) -> bool:
        """是否严格模式"""
        ...

    @property
    def category(self) -> Optional[str]:
        """工具类别"""
        ...

    @property
    def tags(self) -> List[str]:
        """工具标签"""
        ...

    async def execute(
        self,
        input_data: Dict[str, Any],
        context: ToolExecutionContext
    ) -> ToolResult:
        """执行工具"""
        ...


# 抽象基类（如果需要强制子类实现）
class BaseTool:
    """工具基类"""

    def __init__(self, permission_context: Optional[Any] = None):
        self.permission_context = permission_context or self._create_default_context()
        self._progress: Optional[ToolProgress] = None

    @property
    @abstractmethod
    def name(self) -> str:
        """工具名称"""
        ...

    @property
    @abstractmethod
    def description(self) -> str:
        """工具描述"""
        ...

    @property
    def input_json_schema(self) -> Optional[dict]:
        """输入Schema（JSON格式）"""
        return None

    @property
    def input_zod_schema(self) -> Optional[Any]:
        """输入Schema（Zod格式）"""
        return None

    @property
    def strict(self) -> bool:
        """是否严格模式"""
        return False

    @property
    def category(self) -> Optional[str]:
        """工具类别"""
        return None

    @property
    def tags(self) -> List[str]:
        """工具标签"""
        return []

    @abstractmethod
    async def execute(
        self,
        input_data: Dict[str, Any],
        context: ToolExecutionContext
    ) -> ToolResult:
        """执行工具"""
        ...

    async def validate_input(
        self,
        input_data: Dict[str, Any]
    ) -> bool:
        """验证输入"""
        try:
            if self.input_zod_schema:
                self.input_zod_schema.validate(input_data)
            return True
        except Exception as e:
            from loguru import logger
            logger.error(f"Input validation failed: {e}")
            return False

    async def get_execution_context(
        self,
        input_data: Dict[str, Any]
    ) -> ToolExecutionContext:
        """获取执行上下文"""
        return ToolExecutionContext(
            model=self.permission_context.get_model() if self.permission_context else self.permission_context.model,
            cwd=self.permission_context.cwd if self.permission_context else self.permission_context.cwd,
            permission_context=self.permission_context,
            messages=self.permission_context.messages if self.permission_context else [],
            abort_signal=self.permission_context.abort_signal if self.permission_context else None,
        )

    def set_progress(
        self,
        status: ToolExecutionStatus,
        message: str,
        percentage: float = 0.0
    ) -> None:
        """设置进度"""
        self._progress = ToolProgress(
            status=status,
            message=message,
            percentage=percentage
        )

        if self.permission_context and self.permission_context.on_progress:
            self.permission_context.on_progress(self._progress)

    def get_progress(self) -> Optional[ToolProgress]:
        """获取进度"""
        return self._progress


class ValidationResult(BaseModel):
    """验证结果"""
    success: bool = Field(default=True, description="是否验证通过")
    message: str = Field(default="", description="验证消息")
    error_code: Optional[int] = Field(default=None, description="错误代码")

    @classmethod
    def success(cls) -> "ValidationResult":
        """成功"""
        return cls(success=True)

    @classmethod
    def failure(cls, message: str, error_code: int = 1) -> "ValidationResult":
        """失败"""
        return cls(success=False, message=message, error_code=error_code)
