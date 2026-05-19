"""Anthropic Provider 实现"""
import asyncio
from typing import Any, Dict, List, Optional, AsyncGenerator
from loguru import logger

from .base import (
    LLMProvider,
    LLMProviderConfig,
    Message,
    ChatCompletionRequest,
    ChatCompletionResponse,
    ToolUse,
    ProviderFactory
)


class AnthropicProvider(LLMProvider):
    """Anthropic Claude Provider"""

    def __init__(self, config: LLMProviderConfig):
        super().__init__(config)
        self.client = None

    def _validate_config(self) -> None:
        """验证 Anthropic 配置"""
        if not self.config.api_key:
            raise ValueError("Anthropic API key is required")

        if not self.config.model:
            raise ValueError("Model name is required")

    def _initialize_client(self) -> None:
        """初始化 Anthropic 客户端"""
        try:
            import anthropic
            self.client = anthropic.AsyncAnthropic(api_key=self.config.api_key)
            logger.info(f"✅ Anthropic client initialized: {self.config.model}")
        except ImportError:
            raise ImportError(
                "anthropic package is required. "
                "Install with: pip install anthropic"
            )

    def _convert_messages(self, messages: List[Message]) -> List[Dict[str, Any]]:
        """转换消息格式"""
        anthropic_messages = []

        for msg in messages:
            anthropic_messages.append({
                "role": msg.role,
                "content": msg.content
            })

        return anthropic_messages

    def _convert_tool_calls(self, tool_calls: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """转换工具调用格式"""
        return tool_calls

    def _convert_response_to_dict(
        self,
        response: Any
    ) -> Dict[str, Any]:
        """将 Anthropic 响应转换为字典"""
        return {
            "content": response.content[0].text if response.content else "",
            "model": response.model,
            "usage": {
                "prompt_tokens": response.usage.input_tokens,
                "completion_tokens": response.usage.output_tokens,
                "total_tokens": response.usage.input_tokens + response.usage.output_tokens
            },
            "finish_reason": response.stop_reason,
            "tool_calls": [
                {
                    "id": tc.id,
                    "name": tc.name,
                    "input": tc.input
                }
                for tc in response.tool_calls if hasattr(response, "tool_calls")
            ]
        }

    async def chat_completion(
        self,
        request: ChatCompletionRequest
    ) -> ChatCompletionResponse:
        """聊天完成"""
        try:
            if not self.client:
                self._initialize_client()

            # 构建消息列表
            anthropic_messages = self._convert_messages(request.messages)

            # 构建工具定义
            tools = []
            if request.tools:
                for tool in request.tools:
                    tools.append({
                        "name": tool.get("name", ""),
                        "description": tool.get("description", ""),
                        "input_schema": tool.get("input_schema", {})
                    })

            # 构建请求参数
            params = {
                "model": request.model or self.config.model,
                "max_tokens": request.max_tokens or self.config.max_tokens,
                "temperature": request.temperature or self.config.temperature,
                "top_p": request.top_p or self.config.top_p,
                "system": self.config.system_prompt,
                "messages": anthropic_messages
            }

            # 添加工具调用支持
            if tools and request.tool_choice:
                params["tools"] = tools
                params["tool_choice"] = request.tool_choice

            # 调用 API
            logger.debug(f"Calling Anthropic API: {params['model']}")
            response = await self.client.messages.create(**params)

            # 转换为我们的响应格式
            response_dict = self._convert_response_to_dict(response)

            return ChatCompletionResponse(
                content=response_dict["content"],
                model=response_dict["model"],
                usage=response_dict["usage"],
                finish_reason=response_dict["finish_reason"],
                tool_calls=response_dict.get("tool_calls"),
                metadata=response_dict.get("metadata", {})
            )

        except Exception as e:
            logger.error(f"❌ Anthropic API call failed: {e}")
            raise

    async def chat_completion_stream(
        self,
        request: ChatCompletionRequest
    ) -> AsyncGenerator[str, None]:
        """流式聊天完成"""
        try:
            if not self.client:
                self._initialize_client()

            # 构建消息列表
            anthropic_messages = self._convert_messages(request.messages)

            # 构建工具定义
            tools = []
            if request.tools:
                for tool in request.tools:
                    tools.append({
                        "name": tool.get("name", ""),
                        "description": tool.get("description", ""),
                        "input_schema": tool.get("input_schema", {})
                    })

            # 构建请求参数
            params = {
                "model": request.model or self.config.model,
                "max_tokens": request.max_tokens or self.config.max_tokens,
                "temperature": request.temperature or self.config.temperature,
                "top_p": request.top_p or self.config.top_p,
                "system": self.config.system_prompt,
                "messages": anthropic_messages,
                "stream": True
            }

            # 添加工具调用支持
            if tools and request.tool_choice:
                params["tools"] = tools
                params["tool_choice"] = request.tool_choice

            # 流式调用
            async with self.client.messages.stream(**params) as stream:
                async for text in stream.text_stream:
                    yield text

        except Exception as e:
            logger.error(f"❌ Anthropic stream failed: {e}")
            raise


# 注册 Provider
ProviderFactory.register("anthropic", AnthropicProvider)
