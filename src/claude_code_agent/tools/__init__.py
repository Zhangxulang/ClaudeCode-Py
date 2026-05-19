"""Tools 包"""
from .base import BaseTool, Tool, ToolExecutionContext, ToolResult
from .registry import ToolRegistry
from .dispatcher import ToolDispatcher
from .execution import ToolExecutor
from .hooks import ToolHooks
from .permission import ToolPermissionChecker

# 自动注册所有内置工具
from . import tools as builtin_tools

__all__ = [
    "BaseTool",
    "Tool",
    "ToolExecutionContext",
    "ToolResult",
    "ToolRegistry",
    "ToolDispatcher",
    "ToolExecutor",
    "ToolHooks",
    "ToolPermissionChecker",
]




