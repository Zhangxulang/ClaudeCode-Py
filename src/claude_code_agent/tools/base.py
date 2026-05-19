"""工具基类和接口"""
from typing import Any, Callable, Protocol, runtime_checkable, Optional, Union
from abc import ABC, abstractmethod
from datetime import datetime

from ..models.tool import ToolResult, ToolExecutionContext, ToolProgress, ToolExecutionStatus


# Tool 接口定义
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
    def tags(self) -> list:
        """工具标签"""
        ...

    async def execute(
        self,
        input_data: dict,
        context: ToolExecutionContext
    ) -> ToolResult:
        """执行工具"""
        ...

    async def validate_input(
        self,
        input_data: dict
    ) -> bool:
        """验证输入"""
        ...

    async def get_execution_context(
        self,
        input_data: dict
    ) -> ToolExecutionContext:
        """获取执行上下文"""
        ...


# 抽象基类（强制子类实现）
class BaseTool(ABC):
    """工具基类"""

    def __init__(
        self,
        permission_context: Optional[Any] = None
    ):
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
    def tags(self) -> list:
        """工具标签"""
        return []

    @abstractmethod
    async def execute(
        self,
        input_data: dict,
        context: ToolExecutionContext
    ) -> ToolResult:
        """执行工具"""
        ...

    async def validate_input(
        self,
        input_data: dict
    ) -> bool:
        """验证输入"""
        try:
            if self.input_zod_schema:
                self.input_zod_schema.validate(input_data)
            return True
        except Exception as e:
            from loguru import logger
            logger.error(f"Input validation failed for tool {self.name}: {e}")
            return False

    async def get_execution_context(
        self,
        input_data: dict
    ) -> ToolExecutionContext:
        """获取执行上下文"""
        return ToolExecutionContext(
            model=self.permission_context.get_model() if self.permission_context else "claude-sonnet-4",
            cwd=self.permission_context.cwd if self.permission_context else "/",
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
            percentage=percentage,
            timestamp=datetime.now()
        )

        if self.permission_context and self.permission_context.on_progress:
            self.permission_context.on_progress(self._progress)

    def get_progress(self) -> Optional[ToolProgress]:
        """获取进度"""
        return self._progress

    def _create_default_context(self) -> Any:
        """创建默认上下文"""
        from ..models.permission import create_permission_context
        return create_permission_context()
