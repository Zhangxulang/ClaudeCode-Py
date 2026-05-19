"""Tool 注册表"""
import inspect
from typing import Any, Callable, Dict, List, Optional, Type, Set
from pydantic import BaseModel, Field
from pydantic.config import ConfigDict

from .base import BaseTool, Tool


class ToolRegistration(BaseModel):
    """工具注册信息"""
    model_config = ConfigDict(arbitrary_types_allowed=True)
    tool_class: Type[BaseTool]
    instance: Optional[BaseTool] = None
    priority: int = Field(default=0, description="优先级，数字越大优先级越高")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="元数据")


class ToolRegistry:
    """Tool 注册表"""

    _instance: Optional["ToolRegistry"] = None
    _tools: Dict[str, ToolRegistration] = {}
    _priority_order: List[str] = []

    def __new__(cls) -> "ToolRegistry":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    @classmethod
    def register(
        cls,
        name: str,
        tool_class: Type[BaseTool],
        priority: int = 0,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """注册工具"""
        registration = ToolRegistration(
            tool_class=tool_class,
            priority=priority,
            metadata=metadata or {}
        )
        cls._tools[name] = registration

        # 重新排序
        cls._priority_order = sorted(
            cls._tools.keys(),
            key=lambda k: cls._tools[k].priority
        )

    @classmethod
    def unregister(cls, name: str) -> bool:
        """注销工具"""
        if name in cls._tools:
            del cls._tools[name]
            cls._priority_order.remove(name)
            return True
        return False

    @classmethod
    def get(cls, name: str) -> Optional[Tool]:
        """获取工具"""
        if name not in cls._tools:
            return None

        registration = cls._tools[name]

        # 创建实例（延迟实例化）
        if registration.instance is None:
            registration.instance = registration.tool_class()

        return registration.instance

    @classmethod
    def list_tools(cls) -> List[str]:
        """列出所有工具"""
        return cls._priority_order.copy()

    @classmethod
    def list_tool_classes(cls) -> List[Type[BaseTool]]:
        """列出所有工具类"""
        return [reg.tool_class for reg in cls._tools.values()]

    @classmethod
    def get_all_instances(cls, permission_context: Any = None) -> List[Tool]:
        """获取所有工具实例"""
        tools = []
        for name in cls._priority_order:
            tool = cls.get(name)
            if tool:
                if permission_context and hasattr(tool, '__init__'):
                    # 注入权限上下文
                    if hasattr(tool, 'permission_context'):
                        tool.permission_context = permission_context
                tools.append(tool)
        return tools

    @classmethod
    def create_tool(
        cls,
        name: str,
        **kwargs
    ) -> Optional[Tool]:
        """创建工具实例"""
        tool = cls.get(name)
        if tool:
            return tool
        return None

    @classmethod
    def create_all(cls, permission_context: Any = None) -> List[Tool]:
        """创建所有工具实例"""
        tools = []
        for name in cls._priority_order:
            tool = cls.create_tool(name)
            if tool and permission_context and hasattr(tool, 'permission_context'):
                tool.permission_context = permission_context
            tools.append(tool)
        return tools

    @classmethod
    def register_by_decorator(cls, func: Callable) -> Callable:
        """使用装饰器注册工具（函数式）"""
        def wrapper(*args, **kwargs):
            return func(*args, **kwargs)

        if inspect.isclass(func):
            # 类装饰器
            registration = ToolRegistration(
                tool_class=func,
                priority=0
            )
            cls._tools[func.__name__] = registration
            cls._priority_order = sorted(
                cls._tools.keys(),
                key=lambda k: cls._tools[k].priority
            )
            return func
        else:
            # 函数装饰器（注册函数式工具）
            @functools.wraps(func)
            def wrapped_tool(input_data: dict, context: Any = None) -> dict:
                return func(input_data, context)

            wrapped_tool.__name__ = func.__name__
            wrapped_tool.__doc__ = func.__doc__

            registration = ToolRegistration(
                tool_class=type('FunctionTool', (), {
                    'name': func.__name__,
                    'description': func.__doc__ or '',
                    'execute': lambda self, input_data, context: func(input_data, context),
                }),
                priority=0
            )

            cls._tools[func.__name__] = registration
            cls._priority_order = sorted(
                cls._tools.keys(),
                key=lambda k: cls._tools[k].priority
            )

            return wrapper

    @classmethod
    def clear(cls) -> None:
        """清空注册表"""
        cls._tools.clear()
        cls._priority_order.clear()


# 导入 functools
import functools
