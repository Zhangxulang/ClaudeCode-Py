"""LSP (Language Server Protocol) 工具实现"""
import asyncio
import os
from typing import Any, Dict, Optional
from loguru import logger

from ..base import BaseTool, ToolExecutionContext, ToolResult


class LSPTool(BaseTool):
    """LSP (Language Server Protocol) 工具"""

    def __init__(
        self,
        permission_context: Optional[Any] = None,
        config: Optional[Dict[str, Any]] = None
    ):
        super().__init__(permission_context or self._create_default_context())
        self.config = config or {}

    @property
    def name(self) -> str:
        return "lsp"

    @property
    def description(self) -> str:
        return (
            "Interact with Language Server Protocol servers. "
            "Supports code completion, diagnostics, and document operations."
        )

    @property
    def input_json_schema(self) -> Optional[dict]:
        return {
            "type": "object",
            "properties": {
                "server_name": {
                    "type": "string",
                    "description": "Name of the LSP server"
                },
                "command": {
                    "type": "string",
                    "description": "LSP command to execute"
                },
                "arguments": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    },
                    "description": "LSP command arguments"
                },
                "timeout": {
                    "type": "number",
                    "description": "Request timeout in seconds"
                },
                "cwd": {
                    "type": "string",
                    "description": "Working directory"
                }
            },
            "required": ["server_name", "command"]
        }

    async def execute(
        self,
        input_data: Dict[str, Any],
        context: ToolExecutionContext
    ) -> ToolResult:
        """执行 LSP 请求"""
        server_name = input_data.get("server_name", "")
        command = input_data.get("command", "")
        arguments = input_data.get("arguments", [])
        timeout = input_data.get("timeout", 30)
        cwd = input_data.get("cwd", context.cwd)

        # 验证参数
        if not server_name:
            return ToolResult.failure("❌ server_name is required")

        if not command:
            return ToolResult.failure("❌ command is required")

        # 设置进度
        self.set_progress(
            status="running",
            message=f"LSP: Executing {server_name} {command}",
            percentage=0.0
        )

        # 检查 LSP 工具是否可用
        try:
            from .bash_tool import BashToolWithBlacklist
        except ImportError:
            from .bash_tool import BashTool

        # 使用 bash 工具执行 LSP 命令
        lsp_tool = BashToolWithBlacklist(
            command_blacklist=[
                "rm", "rm -rf", "chmod", "chown",
                "systemctl", "docker", "kill"
            ]
        )

        # 构建 LSP 命令
        full_command = command
        if arguments:
            full_command = f"{command} {' '.join(arguments)}"

        # 执行 LSP 命令
        result = await lsp_tool.execute(
            {
                "command": full_command,
                "cwd": cwd,
                "timeout": timeout
            },
            context
        )

        return result

    def _create_default_context(self) -> Any:
        """创建默认上下文"""
        from ...models.permission import create_permission_context
        return create_permission_context(cwd=os.getcwd())
