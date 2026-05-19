"""Ollama Provider 实现"""
import asyncio
import json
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


class OllamaProvider(LLMProvider):
    """Ollama 本地 LLM Provider"""

    def __init__(self, config: LLMProviderConfig):
        super().__init__(config)
        self.base_url = self.config.base_url or "http://localhost:11434"
        self.client = None

    def _validate_config(self) -> None:
        """验证 Ollama 配置"""
        if not self.config.model:
            raise ValueError("Model name is required")

    def _initialize_client(self) -> None:
        """初始化 Ollama 客户端"""
        try:
            import httpx

            self.client = httpx.AsyncClient(base_url=self.base_url, timeout=120.0)
            logger.info(f"✅ Ollama client initialized: {self.config.model}")
        except ImportError:
            raise ImportError(
                "httpx package is required. "
                "Install with: pip install httpx"
            )

    def _convert_messages(self, messages: List[Message]) -> List[Dict[str, Any]]:
        """转换消息格式"""
        ollama_messages = []

        for msg in messages:
            ollama_messages.append({
                "role": msg.role,
                "content": msg.content
            })

        return ollama_messages

    def _convert_response_to_dict(
        self,
        response: Any
    ) -> Dict[str, Any]:
        """将 Ollama 响应转换为字典"""
        content = ""
        usage = {
            "prompt_tokens": response.get("prompt_eval_count", 0),
            "completion_tokens": response.get("eval_count", 0),
            "total_tokens": response.get("prompt_eval_count", 0) + response.get("eval_count", 0)
        }
        finish_reason = response.get("done_reason", "stop")
        tool_calls = []

        # Ollama chat API 返回的格式
        if isinstance(response, dict):
            # 从 message 字段获取内容
            if "message" in response and isinstance(response["message"], dict):
                content = response["message"].get("content", "")
                # 解析 tool_calls
                tool_calls_list = response["message"].get("tool_calls", [])
                if tool_calls_list:
                    tool_calls = []
                    for tc in tool_calls_list:
                        func = tc.get("function", {})
                        tool_calls.append({
                            "id": func.get("name", ""),
                            "type": "function",
                            "function": {
                                "name": func.get("name", ""),
                                "arguments": json.dumps(func.get("arguments", {}))
                            }
                        })
            # 从 response 字段获取内容（旧格式）
            elif "response" in response:
                content = response.get("response", "")

        return {
            "content": content,
            "model": response.get("model", self.config.model),
            "usage": usage,
            "finish_reason": finish_reason,
            "tool_calls": tool_calls,
            "metadata": {
                "total_duration_ms": response.get("total_duration", 0),
                "load_duration_ms": response.get("load_duration", 0),
                "prompt_eval_duration_ms": response.get("prompt_eval_duration", 0),
                "eval_duration_ms": response.get("eval_duration", 0)
            }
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
            params = {
                "model": request.model or self.config.model,
                "messages": self._convert_messages(request.messages),
                "stream": False,
                "options": {
                    "num_predict": request.max_tokens or self.config.max_tokens,
                    "temperature": request.temperature or self.config.temperature,
                    "top_p": request.top_p or self.config.top_p
                }
            }

            # 添加 tools 和 tool_choice（过滤 None）
            if request.tools is not None:
                params["tools"] = request.tools
            if request.tool_choice is not None:
                params["tool_choice"] = request.tool_choice

            # 调用 API
            logger.debug(f"Calling Ollama API: {params['model']}")
            response = await self.client.post("/api/chat", json=params)
            response.raise_for_status()

            data = response.json()

            # 转换为我们的响应格式
            response_dict = self._convert_response_to_dict(data)

            return ChatCompletionResponse(
                content=response_dict["content"],
                model=response_dict["model"],
                usage=response_dict["usage"],
                finish_reason=response_dict["finish_reason"],
                tool_calls=response_dict.get("tool_calls"),
                metadata=response_dict.get("metadata", {})
            )

        except Exception as e:
            logger.error(f"❌ Ollama API call failed: {e}")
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
            params = {
                "model": request.model or self.config.model,
                "messages": self._convert_messages(request.messages),
                "stream": True,
                "options": {
                    "num_predict": request.max_tokens or self.config.max_tokens,
                    "temperature": request.temperature or self.config.temperature,
                    "top_p": request.top_p or self.config.top_p
                }
            }

            # 流式调用
            async with self.client.stream("POST", "/api/chat", json=params) as response:
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        data_str = line[6:]
                        if data_str == "[DONE]":
                            break
                        try:
                            data = asyncio.to_thread(json.loads, data_str)
                            if data.get("message", {}).get("content"):
                                yield data["message"]["content"]
                        except json.JSONDecodeError:
                            pass

        except Exception as e:
            logger.error(f"❌ Ollama stream failed: {e}")
            raise


# 注册 Provider
ProviderFactory.register("ollama", OllamaProvider)
