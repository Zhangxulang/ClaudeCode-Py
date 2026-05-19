"""Web Fetch 工具实现"""
import asyncio
import os
import re
from typing import Any, Dict, Optional
from urllib.parse import urlparse
from loguru import logger

from ..base import BaseTool, ToolExecutionContext, ToolResult


class WebFetchTool(BaseTool):
    """Web Fetch 工具"""

    def __init__(self, permission_context: Optional[Any] = None):
        super().__init__(permission_context or self._create_default_context())

    @property
    def name(self) -> str:
        return "web_fetch"

    @property
    def description(self) -> str:
        return (
            "Fetch content from a URL. "
            "Supports GET requests with custom headers and query parameters."
        )

    @property
    def input_json_schema(self) -> Optional[dict]:
        return {
            "type": "object",
            "properties": {
                "url": {
                    "type": "string",
                    "description": "URL to fetch"
                },
                "method": {
                    "type": "string",
                    "description": "HTTP method (GET, POST, PUT, DELETE)"
                },
                "headers": {
                    "type": "object",
                    "description": "HTTP headers"
                },
                "params": {
                    "type": "object",
                    "description": "Query parameters"
                },
                "body": {
                    "type": "string",
                    "description": "Request body (for POST/PUT)"
                },
                "timeout": {
                    "type": "number",
                    "description": "Request timeout in seconds"
                },
                "verify_ssl": {
                    "type": "boolean",
                    "description": "Verify SSL certificate"
                }
            },
            "required": ["url"]
        }

    async def execute(
        self,
        input_data: Dict[str, Any],
        context: ToolExecutionContext
    ) -> ToolResult:
        """执行 HTTP 请求"""
        url = input_data.get("url", "")
        method = input_data.get("method", "GET").upper()
        headers = input_data.get("headers", {})
        params = input_data.get("params", {})
        body = input_data.get("body")
        timeout = input_data.get("timeout", 30)
        verify_ssl = input_data.get("verify_ssl", True)

        # 验证 URL
        if not url:
            return ToolResult.failure("❌ url is required")

        # 验证 URL 格式
        parsed_url = urlparse(url)
        if not parsed_url.scheme or not parsed_url.netloc:
            return ToolResult.failure("❌ Invalid URL format")

        # 设置进度
        self.set_progress(
            status="running",
            message=f"Fetching: {method} {url}",
            percentage=0.0
        )

        try:
            import httpx
        except ImportError:
            self.set_progress(
                status="failed",
                message="httpx not installed",
                percentage=100.0
            )
            return ToolResult.failure(
                "❌ httpx is required. Install with: pip install httpx"
            )

        # 准备请求
        request_url = url
        request_headers = headers.copy()

        # 添加用户代理
        if "User-Agent" not in request_headers:
            request_headers["User-Agent"] = (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "Claude Code Agent/1.0"
            )

        # 准备参数
        final_params = {}
        if params:
            final_params = params

        self.set_progress(
            status="running",
            message=f"Connecting to {parsed_url.netloc}...",
            percentage=20.0
        )

        # 发起请求
        try:
            async with httpx.AsyncClient(
                verify=verify_ssl,
                timeout=httpx.Timeout(timeout)
            ) as client:
                response = await client.request(
                    method=method,
                    url=request_url,
                    headers=request_headers,
                    params=final_params,
                    content=body
                )

                self.set_progress(
                    status="running",
                    message=f"Received status {response.status_code}",
                    percentage=60.0
                )

                # 解码响应内容
                try:
                    content = response.text
                    encoding = response.encoding or "utf-8"
                except UnicodeDecodeError:
                    content = response.content.decode("latin-1", errors="replace")
                    encoding = "latin-1"

                # 获取内容大小
                content_size = len(content.encode(encoding))

                # 状态码检查
                if response.status_code >= 400:
                    self.set_progress(
                        status="failed",
                        message=f"HTTP Error: {response.status_code}",
                        percentage=100.0
                    )
                    return ToolResult.failure(
                        f"❌ HTTP {response.status_code}: {url}\n"
                        f"Reason: {response.reason_phrase}"
                    )

                # 获取响应头
                response_headers = dict(response.headers)

                # 移除 Authorization 头
                if "authorization" in response_headers:
                    del response_headers["authorization"]

                self.set_progress(
                    status="complete",
                    message=f"Successfully fetched {url}",
                    percentage=100.0
                )

                return ToolResult.success(
                    content,
                    metadata={
                        "status_code": response.status_code,
                        "content_type": response_headers.get("content-type", ""),
                        "content_length": content_size,
                        "encoding": encoding,
                        "url": url,
                        "response_headers": response_headers,
                        "duration_ms": response.elapsed.total_seconds() * 1000
                    }
                )

        except httpx.TimeoutException:
            self.set_progress(
                status="failed",
                message=f"Request timed out after {timeout} seconds",
                percentage=100.0
            )
            return ToolResult.failure(f"❌ Request timed out after {timeout} seconds")

        except httpx.ConnectError:
            self.set_progress(
                status="failed",
                message=f"Failed to connect to {parsed_url.netloc}",
                percentage=100.0
            )
            return ToolResult.failure(f"❌ Failed to connect to {parsed_url.netloc}")

        except httpx.ConnectTimeout:
            self.set_progress(
                status="failed",
                message=f"Connection timed out",
                percentage=100.0
            )
            return ToolResult.failure("❌ Connection timed out")

        except httpx.HTTPStatusError as e:
            self.set_progress(
                status="failed",
                message=f"HTTP Error: {e.response.status_code}",
                percentage=100.0
            )
            return ToolResult.failure(
                f"❌ HTTP Error {e.response.status_code}: {url}"
            )

        except Exception as e:
            self.set_progress(
                status="failed",
                message=str(e),
                percentage=100.0
            )
            return ToolResult.failure(f"❌ Failed to fetch URL: {e}")

    def _create_default_context(self) -> Any:
        """创建默认上下文"""
        from ...models.permission import create_permission_context
        return create_permission_context(cwd=os.getcwd())
