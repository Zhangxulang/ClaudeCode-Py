"""Tool 调度器"""
import asyncio
import time
from typing import Any, Dict, List, Optional, Callable
from loguru import logger

from .base import Tool, ToolExecutionContext, ToolResult
from ..models.tool import ToolCall
from .registry import ToolRegistry
from .permission import ToolPermissionChecker


class ToolDispatcher:
    """Tool 调度器"""

    def __init__(
        self,
        registry: Optional[ToolRegistry] = None,
        permission_checker: Optional[ToolPermissionChecker] = None
    ) -> None:
        self.registry = registry or ToolRegistry()
        self.permission_checker = permission_checker or ToolPermissionChecker()

        # 事件处理器
        self._pre_execute_handlers: List[Callable] = []
        self._post_execute_handlers: List[Callable] = []
        self._result_handlers: List[Callable] = []

    def add_pre_execute_handler(self, handler: Callable) -> None:
        """添加预执行处理器"""
        self._pre_execute_handlers.append(handler)
        logger.debug(f"Added pre-execute hook: {handler.__name__}")

    def remove_pre_execute_handler(self, handler: Callable) -> None:
        """移除预执行处理器"""
        if handler in self._pre_execute_handlers:
            self._pre_execute_handlers.remove(handler)

    def add_post_execute_handler(self, handler: Callable) -> None:
        """添加后执行处理器"""
        self._post_execute_handlers.append(handler)
        logger.debug(f"Added post-execute hook: {handler.__name__}")

    def remove_post_execute_handler(self, handler: Callable) -> None:
        """移除后执行处理器"""
        if handler in self._post_execute_handlers:
            self._post_execute_handlers.remove(handler)

    def add_result_handler(self, handler: Callable) -> None:
        """添加结果处理器"""
        self._result_handlers.append(handler)
        logger.debug(f"Added result handler: {handler.__name__}")

    async def dispatch(
        self,
        tool_call: ToolCall,
        context: ToolExecutionContext
    ) -> ToolResult:
        """调度工具执行"""
        tool_name = tool_call.name
        logger.info(f"🔧 Dispatching tool: {tool_name}")

        # 1. 查找工具
        tool = self.registry.get(tool_name)
        if not tool:
            error_msg = f"❌ Tool not found: {tool_name}"
            logger.error(error_msg)
            return ToolResult.failure(error_msg)

        # 2. 验证输入
        logger.debug(f"🔍 Validating input for tool: {tool_name}")
        if not await tool.validate_input(tool_call.input):
            error_msg = f"❌ Input validation failed for tool: {tool_name}"
            logger.error(error_msg)
            return ToolResult.failure(error_msg)

        # 3. 权限检查
        logger.debug(f"🔐 Checking permissions for tool: {tool_name}")
        permission_result = await self.permission_checker.check_permission(
            tool_name,
            context
        )

        if not permission_result.allowed:
            logger.warning(f"⚠️  Permission denied for tool {tool_name}: {permission_result.reason}")
            return ToolResult.failure(
                f"Permission denied: {permission_result.reason}"
            )

        # 4. 执行预处理钩子
        for handler in self._pre_execute_handlers:
            try:
                logger.debug(f"⚡ Running pre-execute handler: {handler.__name__}")
                if asyncio.iscoroutinefunction(handler):
                    await handler(tool_call, context)
                else:
                    handler(tool_call, context)
            except Exception as e:
                logger.error(f"❌ Pre-execute hook error: {e}")
                raise

        # 5. 执行工具
        logger.info(f"⚙️  Executing tool: {tool_name}")
        execution_context = await tool.get_execution_context(tool_call.input)
        execution_context.tool_use_id = tool_call.id

        # 设置进度回调
        if context.on_progress:
            execution_context.on_progress = context.on_progress

        start_time = time.time()
        try:
            result = await tool.execute(tool_call.input, execution_context)
            duration_ms = int((time.time() - start_time) * 1000)
            result.duration_ms = duration_ms
            result.exit_code = 0 if result.success else 1
        except Exception as e:
            duration_ms = int((time.time() - start_time) * 1000)
            result = ToolResult.failure(
                f"Execution failed: {str(e)}"
            )
            result.duration_ms = duration_ms

        # 6. 记录工具使用
        context.add_message(context.get_message_by_uuid(context.tool_use_id))

        # 7. 执行后处理钩子
        for handler in self._post_execute_handlers:
            try:
                logger.debug(f"⚡ Running post-execute hook: {handler.__name__}")
                if asyncio.iscoroutinefunction(handler):
                    await handler(tool_call, result, context)
                else:
                    handler(tool_call, result, context)
            except Exception as e:
                logger.error(f"❌ Post-execute hook error: {e}")

        # 8. 处理结果
        for handler in self._result_handlers:
            try:
                if asyncio.iscoroutinefunction(handler):
                    await handler(result, context)
                else:
                    handler(result, context)
            except Exception as e:
                logger.error(f"❌ Result handler error: {e}")

        logger.info(
            f"✅ Tool execution completed: {tool_name} "
            f"- success: {result.success}, duration: {duration_ms}ms"
        )

        return result

    async def dispatch_batch(
        self,
        tool_calls: List[ToolCall],
        context: ToolExecutionContext,
        max_concurrent: int = 5
    ) -> List[ToolResult]:
        """批量调度工具执行"""
        results = []
        logger.info(f"📦 Dispatching batch of {len(tool_calls)} tools")

        # 分批执行
        batches = [
            tool_calls[i:i + max_concurrent]
            for i in range(0, len(tool_calls), max_concurrent)
        ]

        for batch in batches:
            logger.info(f"📋 Executing batch of {len(batch)} tools")
            batch_results = await self._execute_batch(batch, context)
            results.extend(batch_results)

        return results

    async def _execute_batch(
        self,
        tool_calls: List[ToolCall],
        context: ToolExecutionContext
    ) -> List[ToolResult]:
        """执行一批工具"""
        results = []

        # 使用 asyncio.gather 并发执行
        tasks = [
            self.dispatch(tool_call, context)
            for tool_call in tool_calls
        ]

        try:
            results = await asyncio.gather(*tasks, return_exceptions=True)
        except Exception as e:
            logger.error(f"❌ Batch execution error: {e}")
            # 为每个工具创建失败结果
            for tool_call in tool_calls:
                results.append(
                    ToolResult.failure(
                        f"Batch execution error: {str(e)}"
                    )
                )

        return results

    def get_available_tools(self) -> List[str]:
        """获取可用工具列表"""
        return self.registry.list_tools()

    def get_tool_info(self, name: str) -> Optional[Dict[str, Any]]:
        """获取工具信息"""
        tool = self.registry.get(name)
        if tool:
            return {
                "name": tool.name,
                "description": tool.description,
                "category": tool.category,
                "tags": tool.tags,
                "strict": tool.strict,
            }
        return None


# 单例实例
_dispatcher_instance: Optional[ToolDispatcher] = None


def get_tool_dispatcher() -> ToolDispatcher:
    """获取 Tool Dispatcher 单例"""
    global _dispatcher_instance
    if _dispatcher_instance is None:
        _dispatcher_instance = ToolDispatcher()
    return _dispatcher_instance
