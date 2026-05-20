"""
测试 memory 模块 —— MemoryManager, SessionMemory, AutoMemory, MemoryRetriever
"""
import pytest
import json
import time
from pathlib import Path
from src.claude_code_agent.memory.manager import MemoryManager, MemoryConfig
from src.claude_code_agent.memory.session_memory import SessionMemory
from src.claude_code_agent.memory.auto_memory import AutoMemory, AutoMemoryConfig
from src.claude_code_agent.memory.retrieval import MemoryRetriever, MemoryRetrievalResult
from src.claude_code_agent.memory.compression import MemoryCompressor
from src.claude_code_agent.models.memory import Memory, MemoryType, MemorySummary, MemoryFile
from src.claude_code_agent.models.message import UserMessage, AssistantMessage


# ========== MemoryManager ==========

class TestMemoryManager:
    def setup_method(self):
        self.mgr = MemoryManager(config=MemoryConfig(storage_dir="/tmp/.test_memory"))

    def test_init(self):
        assert self.mgr.config.storage_dir == "/tmp/.test_memory"
        assert self.mgr.memories == {}

    def test_add_memory(self):
        mem = Memory(file="f1", content="test memory", type=MemoryType.USER_SCOPE)
        result = self.mgr.add_memory(mem)
        assert result is True
        assert len(self.mgr.memories) == 1

    def test_add_duplicate_memory(self):
        mem = Memory(file="f1", content="test memory", type=MemoryType.USER_SCOPE)
        self.mgr.add_memory(mem)
        result = self.mgr.add_memory(mem)
        assert result is False  # 重复，不添加

    def test_add_memories_batch(self):
        mems = [
            Memory(file="f1", content="mem1", type=MemoryType.USER_SCOPE),
            Memory(file="f2", content="mem2", type=MemoryType.PROJECT_SCOPE),
        ]
        count = self.mgr.add_memories(mems)
        assert count == 2
        assert len(self.mgr.memories) == 2

    def test_get_memory(self):
        mem = Memory(file="f1", content="test", type=MemoryType.USER_SCOPE)
        self.mgr.add_memory(mem)
        mid = self.mgr._generate_memory_id(mem)
        fetched = self.mgr.get_memory(mid)
        assert fetched is not None
        assert fetched.content == "test"

    def test_get_memory_not_found(self):
        assert self.mgr.get_memory("nonexistent") is None

    def test_get_memories_all(self):
        self.mgr.add_memory(Memory(file="f1", content="a", type=MemoryType.USER_SCOPE))
        self.mgr.add_memory(Memory(file="f2", content="b", type=MemoryType.PROJECT_SCOPE))
        all_mems = self.mgr.get_memories()
        assert len(all_mems) == 2

    def test_get_memories_by_type(self):
        self.mgr.add_memory(Memory(file="f1", content="a", type=MemoryType.USER_SCOPE))
        self.mgr.add_memory(Memory(file="f2", content="b", type=MemoryType.PROJECT_SCOPE))
        user_mems = self.mgr.get_memories(MemoryType.USER_SCOPE)
        assert len(user_mems) == 1
        assert user_mems[0].type == MemoryType.USER_SCOPE

    def test_search_memories(self):
        self.mgr.add_memory(Memory(file="f1", content="python programming", type=MemoryType.USER_SCOPE))
        self.mgr.add_memory(Memory(file="f2", content="javascript coding", type=MemoryType.PROJECT_SCOPE))
        results = self.mgr.search_memories("python")
        assert len(results) == 1
        assert results[0][0].content == "python programming"

    def test_search_memories_limit(self):
        for i in range(5):
            self.mgr.add_memory(Memory(
                file=f"f{i}", content=f"keyword in memory {i}", type=MemoryType.USER_SCOPE
            ))
        results = self.mgr.search_memories("keyword", limit=3)
        assert len(results) == 3

    def test_update_memory(self):
        mem = Memory(file="f1", content="original", type=MemoryType.USER_SCOPE)
        self.mgr.add_memory(mem)
        mid = self.mgr._generate_memory_id(mem)
        success = self.mgr.update_memory(mid, {"content": "updated"})
        assert success is True
        assert self.mgr.get_memory(mid).content == "updated"

    def test_update_nonexistent_memory(self):
        success = self.mgr.update_memory("nonexistent", {"content": "x"})
        assert success is False

    def test_delete_memory(self):
        mem = Memory(file="f1", content="delete me", type=MemoryType.USER_SCOPE)
        self.mgr.add_memory(mem)
        mid = self.mgr._generate_memory_id(mem)
        result = self.mgr.delete_memory(mid)
        assert result is True
        assert self.mgr.get_memory(mid) is None

    def test_delete_nonexistent(self):
        assert self.mgr.delete_memory("nonexistent") is False

    def test_clear_memories(self):
        self.mgr.add_memory(Memory(file="f1", content="a", type=MemoryType.USER_SCOPE))
        self.mgr.clear_memories()
        assert len(self.mgr.memories) == 0

    def test_get_recent_memories(self):
        self.mgr.add_memory(Memory(file="f1", content="old", type=MemoryType.USER_SCOPE))
        recent = self.mgr.get_recent_memories(limit=1)
        assert len(recent) == 1

    def test_get_memory_count(self):
        assert self.mgr.get_memory_count() == 0
        self.mgr.add_memory(Memory(file="f1", content="a", type=MemoryType.USER_SCOPE))
        assert self.mgr.get_memory_count() == 1


# ========== SessionMemory ==========

class TestSessionMemory:
    def test_init(self):
        sm = SessionMemory(session_id="test_session", storage_dir="/tmp/.test_sessions")
        assert sm.session_id == "test_session"
        assert len(sm.messages) == 0
        assert len(sm.tool_calls) == 0

    def test_add_message(self):
        sm = SessionMemory(session_id="s1", storage_dir="/tmp/.test_sessions")
        msg = UserMessage("hello")
        sm.add_message(msg)
        assert sm.get_message_count() == 1

    def test_add_tool_call(self):
        sm = SessionMemory(session_id="s1", storage_dir="/tmp/.test_sessions")
        sm.add_tool_call("bash", {"cmd": "ls"}, result={"output": "ok"})
        assert sm.get_tool_call_count() == 1
        assert sm.tool_calls[0]["tool_name"] == "bash"

    def test_complete(self):
        sm = SessionMemory(session_id="s1", storage_dir="/tmp/.test_sessions")
        sm.complete()
        assert sm.end_time is not None

    def test_get_duration_seconds(self):
        sm = SessionMemory(session_id="s1", storage_dir="/tmp/.test_sessions")
        duration = sm.get_duration_seconds()
        assert duration > 0

    def test_get_stats(self):
        sm = SessionMemory(session_id="s1", storage_dir="/tmp/.test_sessions")
        sm.add_message(UserMessage("hi"))
        sm.add_tool_call("bash", {})
        stats = sm.get_stats()
        assert stats["session_id"] == "s1"
        assert stats["message_count"] == 1
        assert stats["tool_call_count"] == 1

    def test_to_memories(self):
        sm = SessionMemory(session_id="s1", storage_dir="/tmp/.test_sessions")
        sm.add_message(UserMessage("this is a decision: use python"))
        sm.add_tool_call("bash", {"cmd": "ls"})
        memories = sm.to_memories()
        assert len(memories) > 0

    def test_filter_messages_by_type(self):
        sm = SessionMemory(session_id="s1", storage_dir="/tmp/.test_sessions")
        sm.add_message(UserMessage("hello"))
        sm.add_message(AssistantMessage("hi"))
        filtered = sm.filter_messages_by_type(["user"])
        assert len(filtered) == 1

    def test_get_recent_messages(self):
        sm = SessionMemory(session_id="s1", storage_dir="/tmp/.test_sessions")
        for i in range(5):
            sm.add_message(UserMessage(f"msg{i}"))
        recent = sm.get_recent_messages(3)
        assert len(recent) == 3

    def test_save_and_load(self, tmp_path):
        sm = SessionMemory(session_id="test_save", storage_dir=str(tmp_path))
        sm.add_message(UserMessage("save me"))
        sm.add_tool_call("bash", {"cmd": "test"})
        sm.complete()
        sm.save_to_file("session.json")
        saved_file = Path(sm.storage_path) / "session.json"
        assert saved_file.exists()
        # 加载并验证
        data = json.loads(saved_file.read_text())
        assert data["session_id"] == "test_save"
        assert len(data["messages"]) == 1

    def test_get_messages_by_tool_calls(self):
        sm = SessionMemory(session_id="s1", storage_dir="/tmp/.test_sessions")
        sm.add_message(UserMessage("run bash"))
        sm.add_tool_call("bash", {"cmd": "ls"})
        msgs = sm.get_messages_by_tool_calls(["bash"])
        assert len(msgs) > 0


# ========== AutoMemory ==========

class TestAutoMemory:
    def setup_method(self):
        config = AutoMemoryConfig()
        config.extract_on_messages = 10
        self.am = AutoMemory(config=config)

    def test_init(self):
        assert self.am.config is not None
        assert self.am.memory_manager is not None

    @pytest.mark.asyncio
    async def test_extract_from_messages_empty(self):
        memories = await self.am.extract_from_messages([])
        assert memories == []

    @pytest.mark.asyncio
    async def test_extract_from_messages(self):
        msg = type("Msg", (), {"content": "We decided to use Python for this project"})()
        memories = await self.am.extract_from_messages([msg])
        # 可能提取到记忆（取决于关键词匹配）
        assert isinstance(memories, list)

    @pytest.mark.asyncio
    async def test_extract_from_tool_calls_empty(self):
        memories = await self.am.extract_from_tool_calls([])
        assert memories == []

    @pytest.mark.asyncio
    async def test_extract_from_context_with_decisions(self):
        context = {
            "decisions": ["Use pytest for testing"],
            "preferences": ["Prefer async/await"],
        }
        memories = await self.am.extract_from_context(context)
        assert len(memories) == 2

    def test_is_decision(self):
        assert self.am._is_decision("I decided to use Python") is True
        assert self.am._is_decision("Hello world") is False

    def test_is_preference(self):
        assert self.am._is_preference("I prefer async") is True
        assert self.am._is_preference("Just a fact") is False

    def test_is_best_practice(self):
        assert self.am._is_best_practice("best practice is to use type hints") is True
        assert self.am._is_best_practice("just code") is False

    def test_truncate_content(self):
        short = "short text"
        assert self.am._truncate_content(short) == short
        long = "a" * 1000
        truncated = self.am._truncate_content(long)
        assert len(truncated) <= self.am.config.max_memory_length + 3

    def test_generate_id(self):
        id1 = self.am._generate_id("content")
        id2 = self.am._generate_id("content")
        assert id1 == id2
        assert len(id1) == 16

    def test_extract_message_content_string(self):
        msg = type("Msg", (), {"content": "hello"})()
        assert self.am._extract_message_content(msg) == "hello"

    def test_extract_message_content_list(self):
        msg = type("Msg", (), {"content": ["a", "b"]})()
        content = self.am._extract_message_content(msg)
        assert isinstance(content, str)


# ========== MemoryRetriever ==========

class TestMemoryRetriever:
    def setup_method(self):
        from src.claude_code_agent.memory.manager import MemoryManager, MemoryConfig
        self.mgr = MemoryManager(config=MemoryConfig(storage_dir="/tmp/.test_retrieval"))
        self.retriever = MemoryRetriever(self.mgr)

    def test_init(self):
        assert self.retriever.memory_manager is self.mgr

    @pytest.mark.asyncio
    async def test_search_empty(self):
        result = await self.retriever.search("query")
        assert result.total == 0
        assert result.memories == []

    @pytest.mark.asyncio
    async def test_search_with_memories(self):
        self.mgr.add_memory(Memory(file="f1", content="python coding rules", type=MemoryType.USER_SCOPE))
        result = await self.retriever.search("python", limit=5)
        assert result.total == 1
        assert len(result.memories) == 1

    @pytest.mark.asyncio
    async def test_search_by_type(self):
        self.mgr.add_memory(Memory(file="f1", content="project context", type=MemoryType.PROJECT_SCOPE))
        result = await self.retriever.search("project", limit=5, memory_type="project")
        assert result.total >= 1


class TestMemoryRetrievalResult:
    def test_get_top_k(self):
        from src.claude_code_agent.models.memory import MemoryFile
        mf1 = MemoryFile(path="p1", content="a", type=MemoryType.USER_SCOPE)
        mf2 = MemoryFile(path="p2", content="b", type=MemoryType.USER_SCOPE)
        result = MemoryRetrievalResult(memories=[mf1, mf2], scores=[0.5, 0.9], total=2, query="test")
        top = result.get_top_k(1)
        assert len(top) == 1

    def test_get_average_score_empty(self):
        result = MemoryRetrievalResult(memories=[], scores=[], total=0, query="q")
        assert result.get_average_score() == 0.0

    def test_to_dict(self):
        from src.claude_code_agent.models.memory import MemoryFile
        mf = MemoryFile(path="p", content="test content", type=MemoryType.USER_SCOPE)
        result = MemoryRetrievalResult(memories=[mf], scores=[0.8], total=1, query="test")
        d = result.to_dict()
        assert d["query"] == "test"
        assert d["total"] == 1
        assert d["average_score"] == 0.8


# ========== MemoryCompressor ==========

class TestMemoryCompressor:
    def test_init(self):
        mc = MemoryCompressor()
        assert mc is not None
