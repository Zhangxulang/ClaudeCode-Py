"""Tool Hook 系统"""
import asyncio
from typing import Any, Callable, List
from loguru import logger

from .base import ToolExecutionContext, ToolResult
from ..models.tool import ToolCall


class ToolHooks:
    """Tool Hooks 管理器"""

    def __init__(self):
        # Pre-tool-use hooks
        self.pre_execute_hooks: List[Callable] = []

        # Post-tool-use hooks
        self.post_execute_hooks: List[Callable] = []

        # Tool execution result handlers
        self.result_handlers: List[Callable] = []

    def add_pre_execute_hook(self, hook: Callable) -> None:
        """添加预执行钩子"""
        self.pre_execute_hooks.append(hook)
        logger.debug(f"➕ Added pre-execute hook: {hook.__name__}")

    def remove_pre_execute_hook(self, hook: Callable) -> None:
        """移除预执行钩子"""
        if hook in self.pre_execute_hooks:
            self.pre_execute_hooks.remove(hook)

    def add_post_execute_hook(self, hook: Callable) -> None:
        """添加后执行钩子"""
        self.post_execute_hooks.append(hook)
        logger.debug(f"➕ Added post-execute hook: {hook.__name__}")

    def remove_post_execute_hook(self, hook: Callable) -> None:
        """移除后执行钩子"""
        if hook in self.post_execute_hooks:
            self.post_execute_hooks.remove(hook)

    def add_result_handler(self, handler: Callable) -> None:
        """添加结果处理器"""
        self.result_handlers.append(handler)
        logger.debug(f"➕ Added result handler: {handler.__name__}")

    async def run_pre_execute_hooks(
        self,
        tool_call: ToolCall,
        context: ToolExecutionContext
    ) -> None:
        """运行预执行钩子"""
        for hook in self.pre_execute_hooks:
            try:
                logger.debug(f"⚡ Running pre-execute hook: {hook.__name__}")
                if asyncio.iscoroutinefunction(hook):
                    await hook(tool_call, context)
                else:
                    hook(tool_call, context)
            except Exception as e:
                logger.error(f"❌ Pre-execute hook error: {e}")
                raise

    async def run_post_execute_hooks(
        self,
        tool_call: ToolCall,
        result: ToolResult,
        context: ToolExecutionContext
    ) -> None:
        """运行后执行钩子"""
        for hook in self.post_execute_hooks:
            try:
                logger.debug(f"⚡ Running post-execute hook: {hook.__name__}")
                if asyncio.iscoroutinefunction(hook):
                    await hook(tool_call, result, context)
                else:
                    hook(tool_call, result, context)
            except Exception as e:
                logger.error(f"❌ Post-execute hook error: {e}")

    async def handle_result(
        self,
        result: ToolResult,
        context: ToolExecutionContext
    ) -> None:
        """处理结果"""
        for handler in self.result_handlers:
            try:
                if asyncio.iscoroutinefunction(handler):
                    await handler(result, context)
                else:
                    handler(result, context)
            except Exception as e:
                logger.error(f"❌ Result handler error: {e}")


class CustomPreExecuteHook:
    """自定义预执行钩子示例"""

    async def log_tool_execution(
        self,
        tool_call: ToolCall,
        context: ToolExecutionContext
    ) -> None:
        """记录工具执行"""
        logger.info(f"🔨 Tool about to execute: {tool_call.name}")
        logger.debug(f"   Input: {tool_call.input}")

    async def validate_tool_inputs(
        self,
        tool_call: ToolCall,
        context: ToolExecutionContext
    ) -> None:
        """验证工具输入"""
        # 可以在这里添加输入验证逻辑
        pass


class CustomPostExecuteHook:
    """自定义后执行钩子示例"""

    async def log_tool_result(
        self,
        tool_call: ToolCall,
        result: ToolResult,
        context: ToolExecutionContext
    ) -> None:
        """记录工具结果"""
        if result.success:
            logger.info(f"✅ Tool completed: {tool_call.name}")
        else:
            logger.error(f"❌ Tool failed: {tool_call.name} - {result.error_message}")

    async def update_context(
        self,
        tool_call: ToolCall,
        result: ToolResult,
        context: ToolExecutionContext
    ) -> None:
        """更新上下文"""
        # 可以在这里更新上下文状态
        pass


class CustomResultHandler:
    """自定义结果处理器示例"""

    async def count_successful_tool_calls(
        self,
        result: ToolResult,
        context: ToolExecutionContext
    ) -> None:
        """统计成功工具调用"""
        if result.success:
            context.metadata = context.metadata or {}
            context.metadata["successful_tool_calls"] = (
                context.metadata.get("successful_tool_calls", 0) + 1
            )

    async def track_tool_costs(
        self,
        result: ToolResult,
        context: ToolExecutionContext
    ) -> None:
        """跟踪工具成本"""
        if result.success:
            context.metadata = context.metadata or {}
            context.metadata["total_tool_costs"] = (
                context.metadata.get("total_tool_costs", 0) + 1
            )
