"""
测试 providers 模块 —— LLMProvider 基类, ProviderFactory, Message 等
"""
import pytest
from src.claude_code_agent.providers.base import (
    LLMProvider, LLMProviderConfig, Message, ChatCompletionRequest,
    ChatCompletionResponse, ProviderFactory,
)


# ========== LLMProviderConfig ==========

class TestLLMProviderConfig:
    def test_defaults(self):
        config = LLMProviderConfig(model="test-model")
        assert config.model == "test-model"
        assert config.max_tokens == 8192
        assert config.temperature == 0.7
        assert config.top_p == 1.0
        assert config.enable_streaming is True
        assert config.enable_cache is True

    def test_custom(self):
        config = LLMProviderConfig(
            model="gpt-4",
            max_tokens=4096,
            temperature=0.5,
            api_key="sk-test",
            base_url="https://api.test.com",
        )
        assert config.max_tokens == 4096
        assert config.temperature == 0.5
        assert config.api_key == "sk-test"
        assert config.base_url == "https://api.test.com"

    def test_to_dict(self):
        config = LLMProviderConfig(model="m1")
        d = config.to_dict()
        assert d["model"] == "m1"
        assert "provider_name" in d
        assert "provider_version" in d


# ========== Message ==========

class TestProviderMessage:
    def test_system(self):
        msg = Message.system("system prompt")
        assert msg.role == "system"
        assert msg.content == "system prompt"

    def test_user(self):
        msg = Message.user("hello")
        assert msg.role == "user"
        assert msg.content == "hello"

    def test_assistant(self):
        msg = Message.assistant("response")
        assert msg.role == "assistant"
        assert msg.content == "response"

    def test_metadata(self):
        msg = Message.user("hi", metadata={"source": "test"})
        assert msg.metadata == {"source": "test"}


# ========== ChatCompletionRequest ==========

class TestChatCompletionRequest:
    def test_init(self):
        msgs = [Message.user("hello")]
        req = ChatCompletionRequest(messages=msgs, model="gpt-4", stream=True)
        assert req.model == "gpt-4"
        assert req.stream is True
        assert len(req.messages) == 1

    def test_to_dict(self):
        msgs = [Message.system("sys"), Message.user("usr")]
        req = ChatCompletionRequest(messages=msgs, model="m1", max_tokens=100)
        d = req.to_dict()
        assert d["model"] == "m1"
        assert d["max_tokens"] == 100
        assert len(d["messages"]) == 2
        assert d["messages"][0]["role"] == "system"
        assert d["messages"][1]["role"] == "user"

    def test_defaults(self):
        req = ChatCompletionRequest(messages=[])
        assert req.model is None
        assert req.stream is False
        assert req.tools is None


# ========== ChatCompletionResponse ==========

class TestChatCompletionResponse:
    def test_init(self):
        resp = ChatCompletionResponse(
            content="Hello!",
            model="gpt-4",
            usage={"prompt_tokens": 10, "completion_tokens": 20},
            finish_reason="stop",
        )
        assert resp.content == "Hello!"
        assert resp.model == "gpt-4"
        assert resp.usage == {"prompt_tokens": 10, "completion_tokens": 20}
        assert resp.finish_reason == "stop"


# ========== ProviderFactory ==========

class TestProviderFactory:
    def setup_method(self):
        # 清理注册表
        ProviderFactory._providers = {}

    def test_register_and_create(self):
        class MockProvider(LLMProvider):
            def __init__(self, config):
                super().__init__(config)

            async def chat_completion(self, request):
                return ChatCompletionResponse(
                    content="mock", model="mock", usage={}, finish_reason="stop"
                )

            async def stream_chat_completion(self, request):
                yield ChatCompletionResponse(
                    content="mock", model="mock", usage={}, finish_reason="stop"
                )

        ProviderFactory.register("mock", MockProvider)
        config = LLMProviderConfig(model="mock-v1")
        provider = ProviderFactory.create("mock", config)
        assert isinstance(provider, MockProvider)
        assert provider.config.model == "mock-v1"

    def test_create_case_insensitive(self):
        class UpperMockProvider(LLMProvider):
            def __init__(self, config):
                super().__init__(config)
            async def chat_completion(self, request):
                return ChatCompletionResponse(content="", model="", usage={}, finish_reason="stop")
            async def stream_chat_completion(self, request):
                yield ChatCompletionResponse(content="", model="", usage={}, finish_reason="stop")

        ProviderFactory.register("MyProvider", UpperMockProvider)
        config = LLMProviderConfig(model="v1")
        provider = ProviderFactory.create("myprovider", config)  # 小写
        assert isinstance(provider, UpperMockProvider)

    def test_create_not_found(self):
        with pytest.raises(ValueError, match="not found"):
            ProviderFactory.create("nonexistent", LLMProviderConfig(model="m1"))

    def test_list_providers(self):
        ProviderFactory._providers = {}
        assert ProviderFactory.list_providers() == []

        class P1(LLMProvider):
            def __init__(self, config):
                super().__init__(config)
            async def chat_completion(self, request):
                return ChatCompletionResponse(content="", model="", usage={}, finish_reason="stop")
            async def stream_chat_completion(self, request):
                yield ChatCompletionResponse(content="", model="", usage={}, finish_reason="stop")

        ProviderFactory.register("p1", P1)
        assert "p1" in ProviderFactory.list_providers()


# ========== LLMProvider 基类 ==========

class TestLLMProviderBase:
    def test_init(self):
        config = LLMProviderConfig(model="test")
        provider = DummyProvider(config)
        assert provider.config.model == "test"

    def test_format_messages(self):
        config = LLMProviderConfig(model="test")
        provider = DummyProvider(config)
        msgs = [Message.system("sys"), Message.user("usr")]
        formatted = provider.format_messages(msgs)
        assert len(formatted) == 2
        assert formatted[0]["role"] == "system"
        assert formatted[1]["role"] == "user"

    @pytest.mark.asyncio
    async def test_is_available(self):
        config = LLMProviderConfig(model="test")
        provider = DummyProvider(config)
        available = await provider.is_available()
        assert available is True

    @pytest.mark.asyncio
    async def test_chat_completion(self):
        config = LLMProviderConfig(model="test")
        provider = DummyProvider(config)
        req = ChatCompletionRequest(messages=[Message.user("hi")])
        resp = await provider.chat_completion(req)
        assert resp.content == "mock response"

    @pytest.mark.asyncio
    async def test_stream_chat_completion(self):
        config = LLMProviderConfig(model="test")
        provider = DummyProvider(config)
        req = ChatCompletionRequest(messages=[Message.user("hi")])
        results = []
        async for chunk in provider.stream_chat_completion(req):
            results.append(chunk)
        assert len(results) > 0


class DummyProvider(LLMProvider):
    """用于测试的虚拟 Provider"""

    def __init__(self, config):
        super().__init__(config)

    async def chat_completion(self, request):
        return ChatCompletionResponse(
            content="mock response",
            model=self.config.model,
            usage={"prompt_tokens": 5, "completion_tokens": 10},
            finish_reason="stop",
        )

    async def stream_chat_completion(self, request):
        yield ChatCompletionResponse(
            content="chunk",
            model=self.config.model,
            usage={},
            finish_reason="stop",
        )
