"""LLM Provider 基类定义"""
from typing import Any, Dict, List, Optional, AsyncGenerator, Union
from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class LLMProviderConfig:
    """LLM Provider 配置"""
    # 通用配置
    model: str
    max_tokens: int = 8192
    temperature: float = 0.7
    top_p: float = 1.0

    # 提供商特定配置
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    timeout: int = 60

    # 功能配置
    enable_streaming: bool = True
    enable_cache: bool = True
    system_prompt: Optional[str] = None

    # 元数据
    provider_name: str = "base"
    provider_version: str = "1.0.0"

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "top_p": self.top_p,
            "api_key": self.api_key,
            "base_url": self.base_url,
            "timeout": self.timeout,
            "enable_streaming": self.enable_streaming,
            "enable_cache": self.enable_cache,
            "system_prompt": self.system_prompt,
            "provider_name": self.provider_name,
            "provider_version": self.provider_version
        }


@dataclass
class Message:
    """LLM 消息"""
    role: str
    content: Union[str, List[Dict[str, Any]]]  # 修改为支持列表
    metadata: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def system(cls, content: Union[str, List[Dict[str, Any]]], **kwargs) -> "Message":
        """创建系统消息"""
        return cls(role="system", content=content, **kwargs)

    @classmethod
    def user(cls, content: Union[str, List[Dict[str, Any]]], **kwargs) -> "Message":
        """创建用户消息"""
        return cls(role="user", content=content, **kwargs)

    @classmethod
    def assistant(cls, content: Union[str, List[Dict[str, Any]]], **kwargs) -> "Message":
        """创建助手消息"""
        return cls(role="assistant", content=content, **kwargs)


@dataclass
class ChatCompletionRequest:
    """聊天完成请求"""
    messages: List[Message]
    model: Optional[str] = None
    max_tokens: Optional[int] = None
    temperature: Optional[float] = None
    top_p: Optional[float] = None
    tools: Optional[List[Dict[str, Any]]] = None
    tool_choice: Optional[str] = None
    stream: bool = False

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "messages": [
                {
                    "role": msg.role,
                    "content": msg.content,
                    "metadata": msg.metadata
                }
                for msg in self.messages
            ],
            "model": self.model,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "top_p": self.top_p,
            "tools": self.tools,
            "tool_choice": self.tool_choice,
            "stream": self.stream
        }


@dataclass
class ChatCompletionResponse:
    """聊天完成响应"""
    content: str
    model: str
    usage: Dict[str, int]
    finish_reason: str
    tool_calls: Optional[List[Dict[str, Any]]] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ChatCompletionResponse":
        """从字典创建响应"""
        return cls(
            content=data.get("content", ""),
            model=data.get("model", ""),
            usage=data.get("usage", {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}),
            finish_reason=data.get("finish_reason", ""),
            tool_calls=data.get("tool_calls"),
            metadata=data.get("metadata", {})
        )


@dataclass
class ToolUse:
    """工具调用"""
    id: str
    name: str
    input: Dict[str, Any]

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ToolUse":
        """从字典创建"""
        return cls(
            id=data.get("id", ""),
            name=data.get("name", ""),
            input=data.get("input", {})
        )


class LLMProvider(ABC):
    """LLM Provider 抽象基类"""

    def __init__(self, config: LLMProviderConfig):
        self.config = config
        self._validate_config()

    @property
    def name(self) -> str:
        """Provider 名称"""
        # Use provider field, fallback to provider_name if present
        return getattr(self.config, 'provider', getattr(self.config, 'provider_name', 'unknown'))

    @abstractmethod
    def _validate_config(self) -> None:
        """验证配置（子类实现）"""
        pass

    @abstractmethod
    async def chat_completion(
        self,
        request: ChatCompletionRequest
    ) -> ChatCompletionResponse:
        """聊天完成（子类实现）"""
        pass

    @abstractmethod
    async def chat_completion_stream(
        self,
        request: ChatCompletionRequest
    ) -> AsyncGenerator[str, None]:
        """流式聊天完成（子类实现）"""
        pass

    def get_model_info(self) -> Dict[str, Any]:
        """获取模型信息"""
        return {
            "provider": self.name,
            "model": self.config.model,
            "version": self.config.provider_version
        }

    def format_messages(self, messages: List[Message]) -> List[Dict[str, Any]]:
        """格式化消息"""
        return [
            {
                "role": msg.role,
                "content": msg.content,
                "metadata": msg.metadata
            }
            for msg in messages
        ]

    async def is_available(self) -> bool:
        """检查 Provider 是否可用"""
        try:
            # 这里实现健康检查
            await asyncio.sleep(0.1)
            return True
        except Exception:
            return False


class ProviderFactory:
    """Provider 工厂"""

    _providers: Dict[str, type[LLMProvider]] = {}

    @classmethod
    def register(cls, name: str, provider_class: type[LLMProvider]) -> None:
        """注册 Provider"""
        cls._providers[name] = provider_class
        logger.info(f"✅ Registered LLM provider: {name}")

    @classmethod
    def create(
        cls,
        provider_name: str,
        config: LLMProviderConfig
    ) -> LLMProvider:
        """创建 Provider 实例"""
        # 大小写不敏感查找：将传入的名称转小写
        normalized_name = provider_name.lower()
        provider_class = cls._providers.get(normalized_name)

        if not provider_class:
            raise ValueError(
                f"Provider not found: {provider_name}. "
                f"Available providers: {list(cls._providers.keys())}"
            )

        return provider_class(config)

    @classmethod
    def list_providers(cls) -> List[str]:
        """列出所有注册的 Provider"""
        return list(cls._providers.keys())


import asyncio
from loguru import logger
