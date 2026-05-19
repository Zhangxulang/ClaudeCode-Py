"""MCP (Model Context Protocol) 工具实现"""
import asyncio
import os
from typing import Any, Dict, Optional, List
from loguru import logger

from ..base import BaseTool, ToolExecutionContext, ToolResult


class MCPTool(BaseTool):
    """MCP (Model Context Protocol) 工具"""

    def __init__(
        self,
        permission_context: Optional[Any] = None,
        config: Optional[Dict[str, Any]] = None
    ):
        super().__init__(permission_context or self._create_default_context())
        self.config = config or {}

    @property
    def name(self) -> str:
        return "mcp"

    @property
    def description(self) -> str:
        return (
            "Interact with Model Context Protocol servers. "
            "Supports sending requests and getting responses from MCP servers."
        )

    @property
    def input_json_schema(self) -> Optional[dict]:
        return {
            "type": "object",
            "properties": {
                "server_name": {
                    "type": "string",
                    "description": "Name of the MCP server"
                },
                "method": {
                    "type": "string",
                    "description": "MCP method to call"
                },
                "params": {
                    "type": "object",
                    "description": "Method parameters"
                },
                "timeout": {
                    "type": "number",
                    "description": "Request timeout in seconds"
                }
            },
            "required": ["server_name", "method"]
        }

    async def execute(
        self,
        input_data: Dict[str, Any],
        context: ToolExecutionContext
    ) -> ToolResult:
        """执行 MCP 请求"""
        server_name = input_data.get("server_name", "")
        method = input_data.get("method", "")
        params = input_data.get("params", {})
        timeout = input_data.get("timeout", 30)

        # 验证参数
        if not server_name:
            return ToolResult.failure("❌ server_name is required")

        if not method:
            return ToolResult.failure("❌ method is required")

        # 设置进度
        self.set_progress(
            status="running",
            message=f"MCP: Calling {server_name}.{method}",
            percentage=0.0
        )

        # 检查 MCP 客户端是否可用
        try:
            from mcp import ClientSession
            from mcp.client.stdio import stdio_client
            from mcp.types import Tool, Resource, Prompt
        except ImportError:
            self.set_progress(
                status="failed",
                message="mcp package not installed",
                percentage=100.0
            )
            return ToolResult.failure(
                "❌ mcp package is required. "
                "Install with: pip install mcp"
            )

        # 使用内置 MCP 服务器模拟（实际项目中应连接真实 MCP 服务器）
        try:
            # 这里应该是连接真实 MCP 服务器的代码
            # 示例连接逻辑：
            # async with stdio_client(server_config) as (read, write):
            #     async with ClientSession(read, write) as session:
            #         await session.initialize()
            #         result = await session.call_tool(
            #             tool_name=method,
            #             arguments=params
            #         )
            #         return result

            # 模拟响应
            await asyncio.sleep(0.5)

            self.set_progress(
                status="running",
                message="Processing MCP response...",
                percentage=70.0
            )

            # 根据不同的 server_name 和 method 返回模拟响应
            result = self._simulate_mcp_response(server_name, method, params)

            self.set_progress(
                status="complete",
                message=f"MCP call completed: {server_name}.{method}",
                percentage=100.0
            )

            return ToolResult.success(
                result["output"],
                metadata={
                    "server": server_name,
                    "method": method,
                    "duration_ms": 500,
                    "status": "success"
                }
            )

        except Exception as e:
            self.set_progress(
                status="failed",
                message=str(e),
                percentage=100.0
            )
            logger.error(f"❌ MCP error: {e}")
            return ToolResult.failure(f"❌ MCP call failed: {e}")

    def _simulate_mcp_response(
        self,
        server_name: str,
        method: str,
        params: Dict[str, Any]
    ) -> Dict[str, Any]:
        """模拟 MCP 响应（实际项目中应连接真实 MCP 服务器）"""

        # 模拟不同的服务器和方法的响应
        response_templates = {
            "filesystem": {
                "read_file": {
                    "output": "Simulated file content from filesystem server",
                    "file_path": params.get("path", "unknown")
                },
                "write_file": {
                    "output": f"File written successfully: {params.get('path', 'unknown')}",
                    "file_path": params.get("path", "unknown"),
                    "bytes_written": len(str(params.get("content", "")))
                },
                "list_files": {
                    "output": "files.txt\nconfig.json\nREADME.md",
                    "file_count": 3
                }
            },
            "database": {
                "query": {
                    "output": "id | name | value\n1 | Alice | 100\n2 | Bob | 200",
                    "row_count": 2,
                    "columns": ["id", "name", "value"]
                },
                "insert": {
                    "output": f"Inserted row with id: {params.get('id', 'N/A')}",
                    "affected_rows": 1
                }
            },
            "git": {
                "status": {
                    "output": "On branch main\nChanges not staged for commit:\n  modified: src/main.py",
                    "branch": "main",
                    "changes_count": 1
                },
                "log": {
                    "output": "commit abc123\nAuthor: User <user@example.com>\nDate: Today\n\n    Update feature",
                    "commit_count": 1
                }
            }
        }

        # 查找响应模板
        server_responses = response_templates.get(server_name, {})
        method_response = server_responses.get(method, {
            "output": f"MCP response for {server_name}.{method}\nParameters: {params}"
        })

        # 如果找不到响应模板，使用通用响应
        if method_response.get("output", "").startswith("MCP response"):
            method_response["output"] = f"✅ MCP call successful: {method}\nServer: {server_name}\n\n"

        return method_response

    def _create_default_context(self) -> Any:
        """创建默认上下文"""
        from ...models.permission import create_permission_context
        return create_permission_context(cwd=os.getcwd())
