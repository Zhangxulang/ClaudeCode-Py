"""Bash 工具实现"""
import asyncio
import subprocess
import shlex
import os
from typing import Any, Dict, Optional, List
from loguru import logger

from ..base import BaseTool, ToolExecutionContext, ToolResult


class BashTool(BaseTool):
    """Bash 工具"""

    def __init__(self, permission_context: Optional[Any] = None):
        super().__init__(permission_context or self._create_default_context())

    @property
    def name(self) -> str:
        return "bash"

    @property
    def description(self) -> str:
        return (
            "Execute shell commands and scripts. "
            "Use this tool to run terminal commands, "
            "install packages, or perform system operations."
        )

    @property
    def input_json_schema(self) -> Optional[dict]:
        return {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": "Shell command to execute",
                },
                "cwd": {
                    "type": "string",
                    "description": "Working directory",
                },
                "interactive": {
                    "type": "boolean",
                    "description": "Whether to allow interactive input",
                },
                "timeout": {
                    "type": "number",
                    "description": "Execution timeout in seconds",
                },
                "preview": {
                    "type": "boolean",
                    "description": "Preview command without executing",
                }
            },
            "required": ["command"]
        }

    async def execute(
        self,
        input_data: Dict[str, Any],
        context: ToolExecutionContext
    ) -> ToolResult:
        """执行 Bash 命令"""
        command = input_data.get("command", "")
        cwd = input_data.get("cwd", context.cwd)
        interactive = input_data.get("interactive", False)
        timeout = input_data.get("timeout", 30)
        preview = input_data.get("preview", False)

        # 设置进度
        self.set_progress(
            status="running",
            message=f"Executing: {command}",
            percentage=0.0
        )

        # 预览模式
        if preview:
            self.set_progress(
                status="complete",
                message=f"Preview: {command}",
                percentage=100.0
            )
            return ToolResult.success(
                f"Command preview: {command}\n"
                f"Would execute with: {cwd}"
            )

        # 验证命令
        if not command.strip():
            return ToolResult.failure("❌ Command cannot be empty")

        # 执行命令
        return await self._execute_command(command, cwd, interactive, timeout, context)

    async def _execute_command(
        self,
        command: str,
        cwd: str,
        interactive: bool,
        timeout: int,
        context: ToolExecutionContext
    ) -> ToolResult:
        """执行命令"""
        try:
            # 解析命令
            if " " in command or command.startswith(" "):
                # 多词命令
                cmd_parts = shlex.split(command)
                cmd = cmd_parts[0]
                args = cmd_parts[1:]
            else:
                # 单词命令
                cmd = command.split()[0] if command else ""
                args = command.split()[1:] if len(command.split()) > 1 else []

            self.set_progress(
                status="running",
                message=f"Running: {command}",
                percentage=30.0
            )

            # 设置环境变量
            env = os.environ.copy()
            env["CLAUDE_CODE_TOOL_EXECUTION"] = "true"

            # 执行命令
            process = await asyncio.create_subprocess_exec(
                cmd,
                *args,
                cwd=cwd,
                env=env,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            self.set_progress(
                status="running",
                message=f"Waiting for command to complete...",
                percentage=50.0
            )

            # 等待完成
            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(),
                    timeout=timeout
                )
            except asyncio.TimeoutError:
                process.kill()
                return ToolResult.failure(
                    f"❌ Command timed out after {timeout} seconds"
                )

            self.set_progress(
                status="running",
                message="Processing results...",
                percentage=70.0
            )

            # 处理结果
            exit_code = process.returncode

            # 构建输出
            outputs = []

            if stdout:
                outputs.append(f"📤 Output:\n{stdout.decode('utf-8')}")

            if stderr:
                outputs.append(f"⚠️  Errors:\n{stderr.decode('utf-8')}")

            outputs.append(f"\n📊 Exit code: {exit_code}")

            self.set_progress(
                status="complete",
                message="Command completed successfully",
                percentage=100.0
            )

            result_text = "\n".join(outputs)
            return ToolResult.success(result_text, exit_code=exit_code)

        except FileNotFoundError as e:
            self.set_progress(
                status="failed",
                message=f"❌ Command not found: {e}",
                percentage=100.0
            )
            return ToolResult.failure(f"Command not found: {e}")

        except PermissionError as e:
            self.set_progress(
                status="failed",
                message=f"❌ Permission denied: {e}",
                percentage=100.0
            )
            return ToolResult.failure(f"Permission denied: {e}")

        except Exception as e:
            self.set_progress(
                status="failed",
                message=str(e),
                percentage=100.0
            )
            return ToolResult.failure(f"Execution failed: {e}")

    def _create_default_context(self) -> Any:
        """创建默认上下文"""
        from ...models.permission import create_permission_context
        return create_permission_context(cwd=os.getcwd())


class BashToolWithBlacklist(BashTool):
    """带命令黑名单的 Bash 工具"""

    def __init__(
        self,
        command_blacklist: List[str] = None,
        permission_context: Optional[Any] = None
    ):
        super().__init__(permission_context or self._create_default_context())
        self.blacklist = command_blacklist or [
            "rm", "rm -rf", "chmod", "chown",
            "systemctl", "docker", "kill"
        ]

    async def execute(
        self,
        input_data: Dict[str, Any],
        context: ToolExecutionContext
    ) -> ToolResult:
        """执行 Bash 命令（带黑名单检查）"""
        command = input_data.get("command", "")

        # 检查命令是否在黑名单中
        for blocked in self.blacklist:
            if blocked in command:
                return ToolResult.failure(
                    f"🚫 Command blocked by blacklist: {blocked}"
                )

        return await super().execute(input_data, context)
