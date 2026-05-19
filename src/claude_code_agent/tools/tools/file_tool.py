"""文件工具实现"""
import os
import asyncio
from typing import Any, Dict, Optional, Union, List
from pathlib import Path
from loguru import logger

from ..base import BaseTool, ToolExecutionContext, ToolResult


class FileReadTool(BaseTool):
    """文件读取工具"""

    def __init__(self, permission_context: Optional[Any] = None):
        super().__init__(permission_context or self._create_default_context())

    @property
    def name(self) -> str:
        return "file_read"

    @property
    def description(self) -> str:
        return (
            "Read file contents. "
            "Supports reading specific ranges of files."
        )

    @property
    def input_json_schema(self) -> Optional[dict]:
        return {
            "type": "object",
            "properties": {
                "file_path": {
                    "type": "string",
                    "description": "Path to the file"
                },
                "range": {
                    "type": "object",
                    "properties": {
                        "start": {"type": "number"},
                        "end": {"type": "number"}
                    }
                }
            },
            "required": ["file_path"]
        }

    async def execute(
        self,
        input_data: Dict[str, Any],
        context: ToolExecutionContext
    ) -> ToolResult:
        """读取文件"""
        file_path = input_data.get("file_path", "")
        range_config = input_data.get("range")

        # 验证路径
        if not file_path:
            return ToolResult.failure("❌ file_path is required")

        # 规范化路径
        normalized_path = self._normalize_path(file_path)

        # 检查文件存在
        if not os.path.exists(normalized_path):
            return ToolResult.failure(f"❌ File not found: {file_path}")

        # 检查是否可读
        if not os.path.isfile(normalized_path):
            return ToolResult.failure(f"❌ Path is not a file: {file_path}")

        if not os.access(normalized_path, os.R_OK):
            return ToolResult.failure(f"❌ File is not readable: {file_path}")

        try:
            # 读取文件
            with open(normalized_path, 'r', encoding='utf-8') as f:
                content = f.read()

            # 应用范围限制
            if range_config:
                start = range_config.get("start", 0)
                end = range_config.get("end", len(content))
                content = content[start:end]

            # 获取文件信息
            file_size = os.path.getsize(normalized_path)
            line_count = len(content.split('\n'))

            self.set_progress(
                status="complete",
                message=f"Successfully read {file_path}",
                percentage=100.0
            )

            return ToolResult.success(
                content,
                metadata={
                    "file_size": file_size,
                    "line_count": line_count,
                    "encoding": "utf-8",
                    "path": file_path
                }
            )

        except UnicodeDecodeError:
            # 尝试其他编码
            try:
                with open(normalized_path, 'r', encoding='latin-1') as f:
                    content = f.read()

                self.set_progress(
                    status="complete",
                    message=f"Successfully read {file_path}",
                    percentage=100.0
                )

                return ToolResult.success(
                    content,
                    metadata={
                        "file_size": os.path.getsize(normalized_path),
                        "line_count": len(content.split('\n')),
                        "encoding": "latin-1"
                    }
                )
            except Exception as e:
                self.set_progress(
                    status="failed",
                    message=f"Failed to read file: {e}",
                    percentage=100.0
                )
                return ToolResult.failure(f"❌ Failed to read file: {e}")

        except Exception as e:
            self.set_progress(
                status="failed",
                message=str(e),
                percentage=100.0
            )
            return ToolResult.failure(f"❌ Failed to read file: {e}")

    def _normalize_path(self, file_path: str) -> str:
        """规范化文件路径"""
        return os.path.abspath(os.path.expanduser(file_path))

    def _create_default_context(self) -> Any:
        """创建默认上下文"""
        from ...models.permission import create_permission_context
        return create_permission_context(cwd=os.getcwd())


class FileWriteTool(BaseTool):
    """文件写入工具"""

    def __init__(self, permission_context: Optional[Any] = None):
        super().__init__(permission_context or self._create_default_context())

    @property
    def name(self) -> str:
        return "file_write"

    @property
    def description(self) -> str:
        return (
            "Write content to a file. "
            "Creates parent directories if they don't exist."
        )

    @property
    def input_json_schema(self) -> Optional[dict]:
        return {
            "type": "object",
            "properties": {
                "file_path": {
                    "type": "string",
                    "description": "Path to the file"
                },
                "content": {
                    "type": "string",
                    "description": "Content to write"
                },
                "overwrite": {
                    "type": "boolean",
                    "description": "Overwrite existing file"
                }
            },
            "required": ["file_path", "content"]
        }

    async def execute(
        self,
        input_data: Dict[str, Any],
        context: ToolExecutionContext
    ) -> ToolResult:
        """写入文件"""
        file_path = input_data.get("file_path", "")
        content = input_data.get("content", "")
        overwrite = input_data.get("overwrite", False)

        # 验证路径
        if not file_path:
            return ToolResult.failure("❌ file_path is required")

        # 规范化路径
        normalized_path = self._normalize_path(file_path)

        # 检查是否已存在
        if os.path.exists(normalized_path) and not overwrite:
            return ToolResult.failure(
                f"❌ File already exists: {file_path}. "
                f"Set overwrite=true to replace."
            )

        # 检查权限
        dir_path = os.path.dirname(normalized_path)
        if dir_path and not os.path.exists(dir_path):
            try:
                os.makedirs(dir_path, exist_ok=True)
            except Exception as e:
                return ToolResult.failure(f"❌ Failed to create directory: {e}")

        try:
            self.set_progress(
                status="running",
                message=f"Writing to {file_path}",
                percentage=30.0
            )

            # 写入文件
            with open(normalized_path, 'w', encoding='utf-8') as f:
                f.write(content)

            self.set_progress(
                status="complete",
                message=f"Successfully wrote {file_path}",
                percentage=100.0
            )

            file_size = len(content.encode('utf-8'))

            return ToolResult.success(
                f"✅ Successfully wrote {file_path} ({file_size} bytes)"
            )

        except PermissionError:
            self.set_progress(
                status="failed",
                message=f"❌ Permission denied: {file_path}",
                percentage=100.0
            )
            return ToolResult.failure(f"❌ Permission denied: {file_path}")

        except Exception as e:
            self.set_progress(
                status="failed",
                message=str(e),
                percentage=100.0
            )
            return ToolResult.failure(f"❌ Failed to write file: {e}")

    def _normalize_path(self, file_path: str) -> str:
        """规范化文件路径"""
        return os.path.abspath(os.path.expanduser(file_path))

    def _create_default_context(self) -> Any:
        """创建默认上下文"""
        from ...models.permission import create_permission_context
        return create_permission_context(cwd=os.getcwd())


class FileEditTool(BaseTool):
    """文件编辑工具"""

    def __init__(self, permission_context: Optional[Any] = None):
        super().__init__(permission_context or self._create_default_context())

    @property
    def name(self) -> str:
        return "file_edit"

    @property
    def description(self) -> str:
        return (
            "Edit file content. "
            "Supports replacing specific text ranges."
        )

    @property
    def input_json_schema(self) -> Optional[dict]:
        return {
            "type": "object",
            "properties": {
                "file_path": {
                    "type": "string",
                    "description": "Path to the file"
                },
                "edits": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "old_text": {
                                "type": "string",
                                "description": "Text to replace"
                            },
                            "new_text": {
                                "type": "string",
                                "description": "Replacement text"
                            },
                            "old_start": {
                                "type": "number",
                                "description": "Start line number (1-indexed)"
                            },
                            "old_end": {
                                "type": "number",
                                "description": "End line number (1-indexed)"
                            }
                        }
                    }
                }
            },
            "required": ["file_path", "edits"]
        }

    async def execute(
        self,
        input_data: Dict[str, Any],
        context: ToolExecutionContext
    ) -> ToolResult:
        """编辑文件"""
        file_path = input_data.get("file_path", "")
        edits = input_data.get("edits", [])

        # 验证路径
        if not file_path:
            return ToolResult.failure("❌ file_path is required")

        # 读取文件
        content = await self._read_file(file_path)
        if not content.success:
            return content

        lines = content.content.split('\n')
        edit_count = 0

        for edit in edits:
            # 处理行号范围编辑
            if "old_start" in edit and "old_end" in edit:
                start = edit["old_start"] - 1
                end = edit["old_end"]

                if start >= len(lines):
                    return ToolResult.failure(
                        f"❌ Invalid start line: {edit['old_start']}"
                    )

                lines[start:end] = edit["new_text"].split('\n')
                edit_count += 1

            # 处理文本替换
            elif "old_text" in edit and "new_text" in edit:
                old_text = edit["old_text"]
                new_text = edit["new_text"]

                if old_text not in '\n'.join(lines):
                    logger.warning(
                        f"⚠️  Old text not found in file: {old_text[:50]}..."
                    )
                    continue

                content_str = '\n'.join(lines)
                new_content_str = content_str.replace(old_text, new_text)

                if content_str == new_content_str:
                    logger.warning(
                        f"⚠️  No replacement made: {old_text[:50]}..."
                    )
                    continue

                lines = new_content_str.split('\n')
                edit_count += 1

        # 写回文件
        try:
            self.set_progress(
                status="running",
                message=f"Writing changes to {file_path}",
                percentage=60.0
            )

            with open(file_path, 'w', encoding='utf-8') as f:
                f.write('\n'.join(lines))

            self.set_progress(
                status="complete",
                message=f"Successfully edited {file_path}",
                percentage=100.0
            )

            return ToolResult.success(
                f"✅ Successfully edited {file_path} ({edit_count} edit(s))"
            )

        except Exception as e:
            self.set_progress(
                status="failed",
                message=str(e),
                percentage=100.0
            )
            return ToolResult.failure(f"❌ Failed to edit file: {e}")

    async def _read_file(self, file_path: str) -> ToolResult:
        """读取文件"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            return ToolResult.success(content)
        except Exception as e:
            return ToolResult.failure(f"❌ Failed to read file: {e}")

    def _normalize_path(self, file_path: str) -> str:
        """规范化文件路径"""
        return os.path.abspath(os.path.expanduser(file_path))

    def _create_default_context(self) -> Any:
        """创建默认上下文"""
        from ...models.permission import create_permission_context
        return create_permission_context(cwd=os.getcwd())


class GlobTool(BaseTool):
    """Glob 文件搜索工具"""

    def __init__(self, permission_context: Optional[Any] = None):
        super().__init__(permission_context or self._create_default_context())

    @property
    def name(self) -> str:
        return "glob"

    @property
    def description(self) -> str:
        return (
            "Find files matching a pattern. "
            "Supports glob patterns like *.py, src/**/*.ts, etc."
        )

    @property
    def input_json_schema(self) -> Optional[dict]:
        return {
            "type": "object",
            "properties": {
                "pattern": {
                    "type": "string",
                    "description": "Glob pattern to match files"
                },
                "cwd": {
                    "type": "string",
                    "description": "Working directory"
                }
            },
            "required": ["pattern"]
        }

    async def execute(
        self,
        input_data: Dict[str, Any],
        context: ToolExecutionContext
    ) -> ToolResult:
        """执行 glob 搜索"""
        pattern = input_data.get("pattern", "")
        cwd = input_data.get("cwd", context.cwd)

        if not pattern:
            return ToolResult.failure("❌ pattern is required")

        try:
            # 使用 pathlib 的 glob
            from pathlib import Path

            base_path = Path(cwd)
            matched_files = list(base_path.glob(pattern))

            # 转换为相对路径
            result_files = []
            for file_path in matched_files:
                try:
                    rel_path = file_path.relative_to(base_path)
                    result_files.append(str(rel_path))
                except ValueError:
                    result_files.append(str(file_path))

            result_text = f"✅ Found {len(result_files)} file(s):\n"
            result_text += "\n".join(result_files[:50])

            if len(result_files) > 50:
                result_text += f"\n... and {len(result_files) - 50} more"

            self.set_progress(
                status="complete",
                message=f"Found {len(result_files)} files",
                percentage=100.0
            )

            return ToolResult.success(result_text, metadata={"count": len(result_files)})

        except Exception as e:
            self.set_progress(
                status="failed",
                message=str(e),
                percentage=100.0
            )
            return ToolResult.failure(f"❌ Glob search failed: {e}")

    def _create_default_context(self) -> Any:
        """创建默认上下文"""
        from ...models.permission import create_permission_context
        return create_permission_context(cwd=os.getcwd())
