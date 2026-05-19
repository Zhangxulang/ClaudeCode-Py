"""远程触发工具实现"""
import asyncio
import os
import json
from typing import Any, Dict, Optional
from urllib.parse import urljoin, urlencode
from loguru import logger

from ..base import BaseTool, ToolExecutionContext, ToolResult


class RemoteTriggerTool(BaseTool):
    """远程触发工具"""

    def __init__(
        self,
        permission_context: Optional[Any] = None,
        config: Optional[Dict[str, Any]] = None
    ):
        super().__init__(permission_context or self._create_default_context())
        self.config = config or {}

    @property
    def name(self) -> str:
        return "remote_trigger"

    @property
    def description(self) -> str:
        return (
            "Trigger remote operations via HTTP requests. "
            "Supports webhook calls and remote function execution."
        )

    @property
    def input_json_schema(self) -> Optional[dict]:
        return {
            "type": "object",
            "properties": {
                "webhook_url": {
                    "type": "string",
                    "description": "Webhook URL to trigger"
                },
                "event_name": {
                    "type": "string",
                    "description": "Event name for the trigger"
                },
                "data": {
                    "type": "object",
                    "description": "Payload data to send"
                },
                "method": {
                    "type": "string",
                    "description": "HTTP method (POST, PUT)"
                },
                "headers": {
                    "type": "object",
                    "description": "HTTP headers"
                },
                "timeout": {
                    "type": "number",
                    "description": "Request timeout in seconds"
                }
            },
            "required": ["webhook_url", "event_name"]
        }

    async def execute(
        self,
        input_data: Dict[str, Any],
        context: ToolExecutionContext
    ) -> ToolResult:
        """执行远程触发请求"""
        webhook_url = input_data.get("webhook_url", "")
        event_name = input_data.get("event_name", "")
        data = input_data.get("data", {})
        method = input_data.get("method", "POST").upper()
        headers = input_data.get("headers", {})
        timeout = input_data.get("timeout", 30)

        # 验证参数
        if not webhook_url:
            return ToolResult.failure("❌ webhook_url is required")

        if not event_name:
            return ToolResult.failure("❌ event_name is required")

        # 验证 URL 格式
        from urllib.parse import urlparse
        parsed_url = urlparse(webhook_url)
        if not parsed_url.scheme or not parsed_url.netloc:
            return ToolResult.failure("❌ Invalid webhook URL format")

        # 设置进度
        self.set_progress(
            status="running",
            message=f"Remote trigger: {event_name} → {webhook_url}",
            percentage=0.0
        )

        # 检查 httpx 是否可用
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
        request_headers = headers.copy()
        if "Content-Type" not in request_headers:
            request_headers["Content-Type"] = "application/json"

        # 准备负载
        payload = {"event": event_name}
        if data:
            payload["data"] = data

        # 添加时间戳
        payload["timestamp"] = asyncio.get_event_loop().time()

        self.set_progress(
            status="running",
            message=f"Sending request to {parsed_url.netloc}...",
            percentage=20.0
        )

        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(timeout)
            ) as client:
                response = await client.request(
                    method=method,
                    url=webhook_url,
                    headers=request_headers,
                    json=payload
                )

                self.set_progress(
                    status="running",
                    message=f"Received response: {response.status_code}",
                    percentage=60.0
                )

                # 解码响应
                try:
                    response_data = response.json()
                except json.JSONDecodeError:
                    response_data = response.text

                # 获取响应内容
                content = response.text
                encoding = response.encoding or "utf-8"

                # 检查响应状态
                if response.status_code >= 400:
                    self.set_progress(
                        status="failed",
                        message=f"HTTP Error: {response.status_code}",
                        percentage=100.0
                    )
                    return ToolResult.failure(
                        f"❌ Remote trigger failed: {response.status_code}\n"
                        f"Response: {response_data}"
                    )

                # 获取响应头
                response_headers = dict(response.headers)

                self.set_progress(
                    status="complete",
                    message=f"Remote trigger completed: {event_name}",
                    percentage=100.0
                )

                return ToolResult.success(
                    content,
                    metadata={
                        "status_code": response.status_code,
                        "response_data": response_data,
                        "content_type": response_headers.get("content-type", ""),
                        "event": event_name,
                        "webhook_url": webhook_url,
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

        except Exception as e:
            self.set_progress(
                status="failed",
                message=str(e),
                percentage=100.0
            )
            return ToolResult.failure(f"❌ Remote trigger failed: {e}")

    def _create_default_context(self) -> Any:
        """创建默认上下文"""
        from ...models.permission import create_permission_context
        return create_permission_context(cwd=os.getcwd())
