"""
测试 models 模块 —— 消息、记忆、事件、日志、权限等数据模型
"""
import pytest
import json
from datetime import datetime
from src.claude_code_agent.models.message import (
    ContentType, ContentBlock, TextContent, ToolUseBlock,
    ToolResultBlock, UserMessage, AssistantMessage, SystemMessage,
)
from src.claude_code_agent.models.memory import (
    MemoryType, MemoryFile, Memory, MemorySummary, MemoryRetrievalResult,
)
from src.claude_code_agent.models.event import EventType, StreamEvent
from src.claude_code_agent.models.logs import LogLevel, LogEntry, Session, Transcript, TranscriptMessage
from src.claude_code_agent.models.permission import (
    PermissionMode, PermissionResult, ToolPermissionRules, ToolPermissionContext,
)


# ========== ContentType / ContentBlock 测试 ==========

class TestContentType:
    def test_enum_values(self):
        assert ContentType.TEXT.value == "text"
        assert ContentType.TOOL_USE.value == "tool_use"
        assert ContentType.TOOL_RESULT.value == "tool_result"
        assert ContentType.IMAGE.value == "image"

    def test_enum_membership(self):
        assert "text" in set(m.value for m in ContentType)


class TestContentBlock:
    def test_init(self):
        block = ContentBlock(ContentType.TEXT)
        assert block.type == ContentType.TEXT

    def test_to_dict(self):
        block = ContentBlock(ContentType.IMAGE)
        d = block.to_dict()
        assert d["type"] == ContentType.IMAGE


class TestTextContent:
    def test_init_default(self):
        tc = TextContent()
        assert tc.text == ""
        assert tc.type == ContentType.TEXT

    def test_init_with_text(self):
        tc = TextContent("hello")
        assert tc.text == "hello"

    def test_to_dict(self):
        tc = TextContent("world")
        d = tc.to_dict()
        assert d == {"type": "text", "text": "world"}


class TestToolUseBlock:
    def test_init_default(self):
        t = ToolUseBlock()
        assert t.name == ""
        assert t.input == {}
        assert t.type == ContentType.TOOL_USE
        assert t.id.startswith("toolu_")

    def test_create(self):
        t = ToolUseBlock.create("read_file", {"path": "/tmp"})
        assert t.name == "read_file"
        assert t.input == {"path": "/tmp"}
        assert t.id.startswith("toolu_")

    def test_to_dict(self):
        t = ToolUseBlock.create("bash", {"cmd": "ls"})
        d = t.to_dict()
        assert d["name"] == "bash"
        assert d["input"] == {"cmd": "ls"}
        assert d["type"] == "tool_use"


class TestToolResultBlock:
    def test_init(self):
        tr = ToolResultBlock("toolu_abc", "ok", is_error=False)
        assert tr.tool_use_id == "toolu_abc"
        assert tr.content == "ok"
        assert tr.is_error is False
        assert tr.type == ContentType.TOOL_RESULT

    def test_create(self):
        tr = ToolResultBlock.create("toolu_xyz", {"key": "val"}, is_error=True)
        assert tr.tool_use_id == "toolu_xyz"
        assert tr.is_error is True

    def test_to_dict(self):
        tr = ToolResultBlock.create("tid", "done")
        d = tr.to_dict()
        assert d["content"] == "done"
        assert d["is_error"] is False


# ========== Message 测试 ==========

class TestUserMessage:
    def test_init_string(self):
        msg = UserMessage("hello")
        assert msg.type == "user"
        assert msg.content == "hello"
        assert msg.uuid is not None

    def test_init_with_metadata(self):
        msg = UserMessage("hi", metadata={"source": "cli"})
        assert msg.metadata == {"source": "cli"}

    def test_to_dict_string(self):
        msg = UserMessage("test")
        d = msg.to_dict()
        assert d["role"] == "user"
        assert d["content"] == "test"

    def test_to_dict_with_content_blocks(self):
        tc = TextContent("block1")
        msg = UserMessage([tc])
        d = msg.to_dict()
        assert isinstance(d["content"], list)
        assert d["content"][0]["text"] == "block1"


class TestAssistantMessage:
    def test_init(self):
        msg = AssistantMessage("some response")
        assert msg.type == "assistant"
        assert msg.message["role"] == "assistant"
        assert msg.uuid is not None

    def test_content_property(self):
        msg = AssistantMessage("hello")
        assert msg.content == "hello"

    def test_create(cls):
        msg = AssistantMessage.create("created")
        assert msg.message["content"] == "created"

    def test_to_dict(self):
        msg = AssistantMessage("data")
        d = msg.to_dict()
        assert d["type"] == "assistant"
        assert d["message"]["content"] == "data"


class TestSystemMessage:
    def test_init(self):
        msg = SystemMessage("system prompt")
        assert msg.type == "system"
        assert msg.content == "system prompt"

    def test_create(self):
        msg = SystemMessage.create("hello system")
        assert msg.content == "hello system"

    def test_to_dict(self):
        msg = SystemMessage("prompt")
        d = msg.to_dict()
        assert d["type"] == "system"
        assert d["content"] == "prompt"


# ========== Memory 测试 ==========

class TestMemoryType:
    def test_enum_values(self):
        assert MemoryType.USER_SCOPE.value == "user"
        assert MemoryType.PROJECT_SCOPE.value == "project"
        assert MemoryType.LOCAL_SCOPE.value == "local"
        assert MemoryType.TEAM_SCOPE.value == "team"


class TestMemoryFile:
    def test_init_defaults(self):
        mf = MemoryFile(path="/tmp/mem.json", content="abc", type=MemoryType.USER_SCOPE)
        assert mf.path == "/tmp/mem.json"
        assert mf.content == "abc"
        assert mf.type == MemoryType.USER_SCOPE
        assert mf.tags == []
        assert mf.size_bytes == 0

    def test_to_dict(self):
        mf = MemoryFile(path="p", content="c", type=MemoryType.LOCAL_SCOPE)
        d = mf.to_dict()
        assert d["path"] == "p"
        assert d["type"] == "local"


class TestMemory:
    def test_init_defaults(self):
        mem = Memory(file="f1", content="content1", type=MemoryType.PROJECT_SCOPE)
        assert mem.file == "f1"
        assert mem.content == "content1"
        assert mem.type == MemoryType.PROJECT_SCOPE
        assert mem.relevance_score == 0.0
        assert mem.tags == []

    def test_relevance_score_range(self):
        mem = Memory(file="f", content="c", type=MemoryType.USER_SCOPE, relevance_score=0.5)
        assert 0.0 <= mem.relevance_score <= 1.0


class TestMemorySummary:
    def test_from_messages(self):
        msgs = [
            type("Msg", (), {"content": "first message"})(),
            type("Msg", (), {"content": "second message"})(),
        ]
        summary = MemorySummary.from_messages(msgs, MemoryType.USER_SCOPE)
        assert "first" in summary.text
        assert summary.type == MemoryType.USER_SCOPE
        assert summary.length > 0

    def test_confidence_default(self):
        msgs = [type("Msg", (), {"content": "hello"})()]
        s = MemorySummary.from_messages(msgs, MemoryType.PROJECT_SCOPE)
        assert s.confidence == 0.8


class TestMemoryRetrievalResult:
    def test_empty(self):
        r = MemoryRetrievalResult()
        assert r.has_memories is False
        assert r.total_count == 0

    def test_has_memories(self):
        mf = MemoryFile(path="p", content="c", type=MemoryType.USER_SCOPE)
        r = MemoryRetrievalResult(memories=[mf], total_count=1, retrieved_count=1)
        assert r.has_memories is True

    def test_get_top_k(self):
        mf1 = MemoryFile(path="p1", content="c1", type=MemoryType.USER_SCOPE)
        mf2 = MemoryFile(path="p2", content="c2", type=MemoryType.USER_SCOPE)
        r = MemoryRetrievalResult(memories=[mf1, mf2], total_count=2, retrieved_count=2)
        top = r.get_top_k(1)
        assert len(top) <= 1


# ========== Event 测试 ==========

class TestEventType:
    def test_enum_values(self):
        assert EventType.TEXT.value == "text"
        assert EventType.TOOL_USE.value == "tool_use"
        assert EventType.ERROR.value == "error"


class TestStreamEvent:
    def test_text_event(self):
        ev = StreamEvent.text("hello")
        assert ev.type == EventType.TEXT
        assert ev.text == "hello"

    def test_tool_use_event(self):
        ev = StreamEvent.tool_use("tid_1", "bash", {"cmd": "ls"})
        assert ev.type == EventType.TOOL_USE
        assert ev.tool_use_id == "tid_1"
        assert ev.tool_name == "bash"

    def test_tool_result_event(self):
        ev = StreamEvent.tool_result("tid_1", {"output": "ok"})
        assert ev.type == EventType.TOOL_RESULT
        assert ev.tool_result == {"output": "ok"}

    def test_error_event(self):
        ev = StreamEvent.error("something went wrong")
        assert ev.type == EventType.ERROR
        assert ev.error == "something went wrong"

    def test_progress_event(self):
        ev = StreamEvent.progress(0.5)
        assert ev.type == EventType.TOOL_PROGRESS
        assert ev.progress == 0.5

    def test_stream_complete(self):
        ev = StreamEvent.stream_complete()
        assert ev.type == EventType.STREAM_COMPLETE

    def test_usage_event(self):
        ev = StreamEvent.usage(input_tokens=10, output_tokens=20)
        assert ev.type == EventType.USAGE
        assert ev.usage == {"input_tokens": 10, "output_tokens": 20}

    def test_repr(self):
        ev = StreamEvent.text("hi")
        assert repr(ev).startswith("StreamEvent(")


# ========== Log 测试 ==========

class TestLogLevel:
    def test_values(self):
        assert LogLevel.DEBUG.value == "debug"
        assert LogLevel.INFO.value == "info"
        assert LogLevel.ERROR.value == "error"


class TestLogEntry:
    def test_init(self):
        entry = LogEntry(level=LogLevel.INFO, logger="test", message="hello")
        assert entry.level == LogLevel.INFO
        assert entry.message == "hello"
        assert entry.timestamp is not None

    def test_to_dict(self):
        entry = LogEntry(level=LogLevel.ERROR, logger="mod", message="err")
        d = entry.to_dict()
        assert d["level"] == "error"
        assert d["message"] == "err"

    def test_to_json(self):
        entry = LogEntry(level=LogLevel.DEBUG, logger="x", message="test")
        json_str = entry.to_json()
        parsed = json.loads(json_str)
        assert parsed["level"] == "debug"


class TestSession:
    def test_init(self):
        s = Session(name="test-session")
        assert s.name == "test-session"
        assert s.status == "active"
        assert s.id is not None

    def test_duration_none_when_not_ended(self):
        s = Session()
        assert s.duration is None

    def test_duration_after_complete(self):
        s = Session()
        s.complete()
        assert s.duration is not None
        assert s.duration > 0

    def test_message_count(self):
        s = Session()
        s.add_message({"type": "user", "content": "hi"})
        s.add_message({"type": "assistant", "content": "hello"})
        assert s.message_count == 2

    def test_complete(self):
        s = Session()
        s.complete(key="val")
        assert s.status == "completed"
        assert s.ended_at is not None
        assert s.metadata.get("key") == "val"

    def test_to_dict(self):
        s = Session(name="s1")
        d = s.to_dict()
        assert d["name"] == "s1"
        assert d["status"] == "active"


class TestTranscriptMessage:
    def test_from_message(self):
        msg = UserMessage("hello")
        tm = TranscriptMessage.from_message(msg)
        assert tm.type == "user"
        assert tm.uuid == msg.uuid

    def test_to_dict(self):
        tm = TranscriptMessage(type="assistant", content="hi")
        d = tm.to_dict()
        assert d["type"] == "assistant"
        assert d["content"] == "hi"


class TestTranscript:
    def test_add_message(self):
        t = Transcript(session_id="s1")
        assert len(t.messages) == 0
        t.add_message(message=UserMessage("hi"))
        assert len(t.messages) == 1

    def test_add_tool_call(self):
        t = Transcript(session_id="s1")
        t.add_tool_call("bash", {"cmd": "ls"}, parent_uuid="p1")
        assert len(t.messages) == 1
        assert "bash" in t.messages[0].content

    def test_save_and_load(self, tmp_path):
        t = Transcript(session_id="s1")
        t.add_message(message=UserMessage("hello"))
        file_path = str(tmp_path / "transcript.json")
        t.save_to_file(file_path)
        loaded = Transcript.load_from_file(file_path)
        assert loaded.session_id == "s1"
        assert len(loaded.messages) == 1


# ========== Permission 测试 ==========

class TestPermissionMode:
    def test_values(self):
        assert PermissionMode.DEFAULT.value == "default"
        assert PermissionMode.BYPASS.value == "bypass"
        assert PermissionMode.ASK.value == "ask"


class TestPermissionResult:
    def test_allowed(self):
        r = PermissionResult.allowed("just because")
        assert r.allowed is True
        assert r.reason == "just because"
        assert bool(r) is True

    def test_denied(self):
        r = PermissionResult.denied("not allowed", interactive=True)
        assert r.allowed is False
        assert r.interactive is True
        assert bool(r) is False


class TestToolPermissionRules:
    def test_init(self):
        rules = ToolPermissionRules(
            allow={"file_read"},
            deny={"file_delete"},
            ask={"bash"},
        )
        assert "file_read" in rules.allow
        assert "file_delete" in rules.deny
        assert "bash" in rules.ask


class TestToolPermissionContext:
    def test_init_defaults(self):
        ctx = ToolPermissionContext()
        assert ctx.mode == PermissionMode.DEFAULT
        assert ctx.cwd == "/"
        assert ctx.messages == []

    def test_check_tool_permission_allow(self):
        rules = ToolPermissionRules(allow={"file_read"})
        ctx = ToolPermissionContext(always_allow_rules=rules)
        result = ctx.check_tool_permission("file_read")
        assert result.allowed is True

    def test_check_tool_permission_deny(self):
        rules = ToolPermissionRules(deny={"file_delete"})
        ctx = ToolPermissionContext(always_deny_rules=rules)
        result = ctx.check_tool_permission("file_delete")
        assert result.allowed is False

    def test_check_tool_permission_ask(self):
        rules = ToolPermissionRules(ask={"bash"})
        ctx = ToolPermissionContext(always_ask_rules=rules)
        result = ctx.check_tool_permission("bash")
        assert result.allowed is False
        assert result.interactive is True

    def test_bypass_mode(self):
        ctx = ToolPermissionContext(mode=PermissionMode.BYPASS)
        result = ctx.check_tool_permission("any_tool")
        assert result.allowed is True

    def test_to_dict(self):
        ctx = ToolPermissionContext()
        d = ctx.to_dict()
        assert "mode" in d


def test_create_permission_context():
    from src.claude_code_agent.models.permission import create_permission_context
    ctx = create_permission_context(mode=PermissionMode.BYPASS)
    assert ctx.mode == PermissionMode.BYPASS
