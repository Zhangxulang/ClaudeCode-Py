"""Gemini Provider 实现"""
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


class GeminiProvider(LLMProvider):
    """Google Gemini Provider"""

    def __init__(self, config: LLMProviderConfig):
        super().__init__(config)
        self.client = None

    def _validate_config(self) -> None:
        """验证 Gemini 配置"""
        if not self.config.api_key:
            raise ValueError("Google API key is required")

        if not self.config.model:
            # 默认使用 gemini-pro
            self.config.model = "gemini-pro"

    def _initialize_client(self) -> None:
        """初始化 Gemini 客户端"""
        try:
            from google import genai
            from google.genai import types

            self.client = genai.Client(api_key=self.config.api_key)
            logger.info(f"✅ Gemini client initialized: {self.config.model}")
        except ImportError:
            raise ImportError(
                "google-genai package is required. "
                "Install with: pip install google-genai"
            )

    def _convert_messages(self, messages: List[Message]) -> List[Dict[str, Any]]:
        """转换消息格式"""
        gemini_messages = []

        for msg in messages:
            gemini_messages.append({
                "role": msg.role,
                "parts": [{"text": msg.content}]
            })

        return gemini_messages

    def _convert_response_to_dict(
        self,
        response: Any
    ) -> Dict[str, Any]:
        """将 Gemini 响应转换为字典"""
        content = ""
        usage = {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0
        }
        finish_reason = "stop"
        tool_calls = []

        # Gemini 的响应格式
        if hasattr(response, "text"):
            content = response.text

        if hasattr(response, "usage_metadata"):
            usage = {
                "prompt_tokens": response.usage_metadata.prompt_token_count,
                "completion_tokens": response.usage_metadata.candidates_token_count,
                "total_tokens": response.usage_metadata.total_token_count
            }

        return {
            "content": content,
            "model": getattr(response, "model", self.config.model),
            "usage": usage,
            "finish_reason": finish_reason,
            "tool_calls": tool_calls
        }

    async def chat_completion(
        self,
        request: ChatCompletionRequest
    ) -> ChatCompletionResponse:
        """聊天完成"""
        try:
            if not self.client:
                self._initialize_client()

            # 构建请求参数
            model = request.model or self.config.model

            # 转换消息
            contents = self._convert_messages(request.messages)

            # 构建响应配置
            response_config = types.GenerateContentConfig(
                max_output_tokens=request.max_tokens or self.config.max_tokens,
                temperature=request.temperature or self.config.temperature,
                top_p=request.top_p or self.config.top_p,
            )

            # 调用 API
            logger.debug(f"Calling Gemini API: {model}")
            response = await self.client.models.generate_content(
                model=model,
                contents=contents,
                config=response_config
            )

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
            logger.error(f"❌ Gemini API call failed: {e}")
            raise

    async def chat_completion_stream(
        self,
        request: ChatCompletionRequest
    ) -> AsyncGenerator[str, None]:
        """流式聊天完成"""
        try:
            if not self.client:
                self._initialize_client()

            # 构建请求参数
            model = request.model or self.config.model

            # 转换消息
            contents = self._convert_messages(request.messages)

            # 构建响应配置
            response_config = types.GenerateContentConfig(
                max_output_tokens=request.max_tokens or self.config.max_tokens,
                temperature=request.temperature or self.config.temperature,
                top_p=request.top_p or self.config.top_p,
                stream=True
            )

            # 流式调用
            async for chunk in self.client.models.generate_content_stream(
                model=model,
                contents=contents,
                config=response_config
            ):
                if chunk.text:
                    yield chunk.text

        except Exception as e:
            logger.error(f"❌ Gemini stream failed: {e}")
            raise


# 注册 Provider
ProviderFactory.register("gemini", GeminiProvider)
