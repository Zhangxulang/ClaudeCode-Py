"""DeepSeek Provider 实现"""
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


class DeepSeekProvider(LLMProvider):
    """DeepSeek Provider - 使用 OpenAI 兼容接口"""

    def __init__(self, config: LLMProviderConfig):
        super().__init__(config)
        self.client = None

    def _validate_config(self) -> None:
        """验证 DeepSeek 配置"""
        if not self.config.api_key:
            raise ValueError("DeepSeek API key is required")

        if not self.config.model:
            raise ValueError("Model name is required")

        # 如果没有设置 base_url，使用默认的 DeepSeek API 地址
        if not self.config.base_url:
            self.config.base_url = "https://api.deepseek.com/v1"
        elif not self.config.base_url.endswith("/v1"):
            self.config.base_url = f"{self.config.base_url.rstrip('/')}/v1"

    def _initialize_client(self) -> None:
        """初始化 OpenAI 兼容客户端"""
        try:
            from openai import AsyncOpenAI

            kwargs = {
                "api_key": self.config.api_key
            }

            if self.config.base_url:
                kwargs["base_url"] = self.config.base_url

            self.client = AsyncOpenAI(**kwargs)
            logger.info(f"✅ DeepSeek client initialized: {self.config.model}")
        except ImportError:
            raise ImportError(
                "openai package is required. "
                "Install with: pip install openai"
            )

    def _convert_messages(self, messages: List[Message]) -> List[Dict[str, Any]]:
        """转换消息格式"""
        openai_messages = []

        for msg in messages:
            content = msg.content
            # 如果 content 是列表，转换为字符串
            if isinstance(content, list):
                content_str = ""
                for block in content:
                    if isinstance(block, str):
                        content_str += block
                    else:
                        # 尝试获取 block 的 text 或转换为字典
                        if hasattr(block, 'text'):
                            content_str += block.text
                        elif hasattr(block, 'to_dict'):
                            # 如果有 to_dict 方法，转换为字典后格式化为字符串
                            block_dict = block.to_dict()
                            content_str += str(block_dict)
                        else:
                            # 默认转换为字符串
                            content_str += str(block)
                content = content_str
            elif content is None:
                content = ""

            openai_messages.append({
                "role": msg.role,
                "content": content
            })

        return openai_messages

    def _convert_tool_calls(self, tool_calls: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """转换工具调用格式"""
        return tool_calls

    def _convert_response_to_dict(
        self,
        response: Any
    ) -> Dict[str, Any]:
        """将 OpenAI 兼容响应转换为字典"""
        usage = response.usage.model_dump() if hasattr(response, "usage") else {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0
        }

        # 提取文本内容
        content = ""
        if response.choices:
            choice = response.choices[0]
            if choice.message.content:
                content = choice.message.content
            elif choice.message.tool_calls:
                content = choice.message.content or ""

        return {
            "content": content,
            "model": response.model,
            "usage": usage,
            "finish_reason": choice.finish_reason if response.choices else "stop",
            "tool_calls": [
                {
                    "id": tc.id,
                    "name": tc.function.name,
                    "input": tc.function.arguments
                }
                for choice in response.choices
                for tc in choice.message.tool_calls or []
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
            openai_messages = self._convert_messages(request.messages)

            # 构建工具定义
            tools = []
            if request.tools:
                for tool in request.tools:
                    tools.append({
                        "type": "function",
                        "function": {
                            "name": tool.get("name", ""),
                            "description": tool.get("description", ""),
                            "parameters": tool.get("input_schema", {})
                        }
                    })

            # 构建请求参数
            params = {
                "model": request.model or self.config.model,
                "messages": openai_messages,
                "max_tokens": request.max_tokens or self.config.max_tokens,
                "temperature": request.temperature or self.config.temperature,
                "top_p": request.top_p or self.config.top_p,
            }

            # 添加工具调用支持
            if tools and request.tool_choice:
                params["tools"] = tools
                params["tool_choice"] = request.tool_choice

            # 调用 API
            logger.debug(f"Calling DeepSeek API: {params['model']}")
            response = await self.client.chat.completions.create(**params)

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
            logger.error(f"❌ DeepSeek API call failed: {e}")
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
            openai_messages = self._convert_messages(request.messages)

            # 构建工具定义
            tools = []
            if request.tools:
                for tool in request.tools:
                    tools.append({
                        "type": "function",
                        "function": {
                            "name": tool.get("name", ""),
                            "description": tool.get("description", ""),
                            "parameters": tool.get("input_schema", {})
                        }
                    })

            # 构建请求参数
            params = {
                "model": request.model or self.config.model,
                "messages": openai_messages,
                "max_tokens": request.max_tokens or self.config.max_tokens,
                "temperature": request.temperature or self.config.temperature,
                "top_p": request.top_p or self.config.top_p,
                "stream": True
            }

            # 添加工具调用支持
            if tools and request.tool_choice:
                params["tools"] = tools
                params["tool_choice"] = request.tool_choice

            # 流式调用
            async for chunk in self.client.chat.completions.create(**params):
                if chunk.choices:
                    choice = chunk.choices[0]
                    if choice.delta.content:
                        yield choice.delta.content

        except Exception as e:
            logger.error(f"❌ DeepSeek stream failed: {e}")
            raise


# 注册 Provider
ProviderFactory.register("deepseek", DeepSeekProvider)
