"""Tool 执行器"""
import asyncio
import time
from typing import Any, Dict, List, Optional
from loguru import logger

from .base import BaseTool, ToolExecutionContext, ToolResult, ToolProgress, ToolExecutionStatus
from .dispatcher import ToolDispatcher


class ToolExecutor:
    """Tool 执行器"""

    def __init__(self, dispatcher: Optional[ToolDispatcher] = None):
        self.dispatcher = dispatcher or get_tool_dispatcher()

    async def execute_tool(
        self,
        tool_name: str,
        input_data: Dict[str, Any],
        context: Optional[ToolExecutionContext] = None
    ) -> ToolResult:
        """执行工具"""
        if context is None:
            context = self._create_default_context()

        # 1. 构造工具调用
        tool_call = ToolCall(
            id=f"toolu_{int(time.time() * 1000000)}",
            name=tool_name,
            input=input_data
        )

        # 2. 调度执行
        result = await self.dispatcher.dispatch(tool_call, context)

        return result

    async def execute_tools_in_sequence(
        self,
        tool_calls: List[Dict[str, Any]],
        context: Optional[ToolExecutionContext] = None
    ) -> List[ToolResult]:
        """按顺序执行工具"""
        if context is None:
            context = self._create_default_context()

        results = []

        for tool_call_dict in tool_calls:
            tool_call = ToolCall(
                id=f"toolu_{int(time.time() * 1000000)}",
                name=tool_call_dict["name"],
                input=tool_call_dict.get("input", {})
            )

            result = await self.dispatcher.dispatch(tool_call, context)
            results.append(result)

            # 检查是否需要中断
            if not result.success:
                logger.warning(
                    f"⚠️  Tool execution failed: {tool_call.name} - {result.error_message}"
                )
                break

        return results

    async def execute_tools_in_parallel(
        self,
        tool_calls: List[Dict[str, Any]],
        context: Optional[ToolExecutionContext] = None,
        max_concurrent: int = 5
    ) -> List[ToolResult]:
        """并行执行工具"""
        if context is None:
            context = self._create_default_context()

        # 分批执行
        batches = [
            tool_calls[i:i + max_concurrent]
            for i in range(0, len(tool_calls), max_concurrent)
        ]

        results = []
        for batch in batches:
            logger.info(f"📦 Executing batch of {len(batch)} tools")
            batch_results = await self.dispatcher.dispatch_batch(
                [ToolCall(
                    id=f"toolu_{int(time.time() * 1000000)}",
                    name=tc["name"],
                    input=tc.get("input", {})
                ) for tc in batch],
                context
            )
            results.extend(batch_results)

        return results

    def create_execution_context(
        self,
        cwd: str = "/",
        model: str = "claude-sonnet-4"
    ) -> ToolExecutionContext:
        """创建执行上下文"""
        from ..models.permission import create_permission_context

        permission_context = create_permission_context(cwd=cwd, model=model)

        return ToolExecutionContext(
            model=model,
            cwd=cwd,
            permission_context=permission_context
        )

    def _create_default_context(self) -> ToolExecutionContext:
        """创建默认上下文"""
        return self.create_execution_context()


# 导入依赖
from .dispatcher import ToolDispatcher, get_tool_dispatcher
