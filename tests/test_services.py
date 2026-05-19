"""
测试 services 模块 —— MemoryExtractor
"""
import pytest
from src.claude_code_agent.services.extractMemories import MemoryExtractor
from src.claude_code_agent.models.message import UserMessage, AssistantMessage
from src.claude_code_agent.models.memory import MemoryType


class TestMemoryExtractor:
    def test_init(self):
        extractor = MemoryExtractor()
        assert extractor is not None
        assert extractor.auto_memory is not None

    @pytest.mark.asyncio
    async def test_extract_from_messages_empty(self):
        extractor = MemoryExtractor()
        memories = await extractor.extract_from_messages([])
        assert memories == []

    @pytest.mark.asyncio
    async def test_extract_from_messages_with_content(self):
        extractor = MemoryExtractor()
        msg = type("Msg", (), {"content": "We decided to use Python for this project"})()
        memories = await extractor.extract_from_messages([msg])
        assert isinstance(memories, list)

    @pytest.mark.asyncio
    async def test_extract_from_conversation(self):
        extractor = MemoryExtractor()
        conversation = [
            {"type": "user", "content": "Let's use Python for this project"},
            {"type": "assistant", "content": "Good decision, Python is great for this"},
        ]
        memories = await extractor.extract_from_conversation(conversation)
        assert isinstance(memories, list)

    @pytest.mark.asyncio
    async def test_extract_decisions(self):
        extractor = MemoryExtractor()
        conversation = [
            {"type": "user", "content": "I decided to use pytest for testing"},
        ]
        decisions = await extractor.extract_decisions(conversation)
        assert isinstance(decisions, list)

    @pytest.mark.asyncio
    async def test_extract_preferences(self):
        extractor = MemoryExtractor()
        conversation = [
            {"type": "user", "content": "I prefer async/await pattern"},
        ]
        preferences = await extractor.extract_preferences(conversation)
        assert isinstance(preferences, list)

    @pytest.mark.asyncio
    async def test_search_relevant(self):
        extractor = MemoryExtractor()
        conversation = [
            {"type": "user", "content": "We use Python and pytest"},
        ]
        relevant = await extractor.search_relevant("Python", conversation)
        assert isinstance(relevant, list)

    @pytest.mark.asyncio
    async def test_summarize_conversation(self):
        extractor = MemoryExtractor()
        conversation = [
            {"type": "user", "content": "Let's use Python for this project"},
            {"type": "assistant", "content": "Good idea, Python is versatile"},
        ]
        summary = await extractor.summarize_conversation(conversation)
        assert "total_memories" in summary
        assert "key_decisions" in summary
