"""
测试 prompts 模块 —— PromptBuilder, SystemPrompts, ToolPrompts, ContextPrompts, MemoryPrompts
"""
import pytest
from src.claude_code_agent.prompts.builder import PromptBuilder, PromptContext
from src.claude_code_agent.prompts.system import SystemPrompts
from src.claude_code_agent.prompts.tool import ToolPrompts
from src.claude_code_agent.prompts.context import ContextPrompts
from src.claude_code_agent.prompts.memory import MemoryPrompts


# ========== SystemPrompts ==========

class TestSystemPrompts:
    def test_get_base_prompt(self):
        sp = SystemPrompts()
        prompt = sp.get_base_prompt()
        assert isinstance(prompt, str)
        assert len(prompt) > 50
        assert "code analysis" in prompt.lower()

    def test_get_prompt_default(self):
        sp = SystemPrompts()
        prompt = sp.get_prompt("nonexistent")
        assert prompt == sp.BASE_PROMPT

    def test_get_prompt_custom(self):
        sp = SystemPrompts()
        analysis = sp.get_prompt("analysis")
        assert "analyzing code" in analysis.lower()

    def test_set_prompt(self):
        sp = SystemPrompts()
        sp.set_prompt("custom", "Custom prompt content")
        assert sp.get_prompt("custom") == "Custom prompt content"

    def test_get_all_prompts(self):
        sp = SystemPrompts()
        all_p = sp.get_all_prompts()
        assert "base" in all_p
        assert "analysis" in all_p
        assert "editing" in all_p
        assert "review" in all_p


# ========== ToolPrompts ==========

class TestToolPrompts:
    def test_get_tool_usage_guide(self):
        tp = ToolPrompts()
        guide = tp.get_tool_usage_guide()
        assert isinstance(guide, str)
        assert "file_read" in guide

    def test_get_tool_suggestion_prompt(self):
        tp = ToolPrompts()
        prompt = tp.get_tool_suggestion_prompt()
        assert "tool" in prompt.lower()

    def test_get_edit_best_practices(self):
        tp = ToolPrompts()
        practices = tp.get_edit_best_practices()
        assert "edit" in practices.lower()

    def test_suggest_tools_for_task_read(self):
        tp = ToolPrompts()
        tools = tp.suggest_tools_for_task("read this file and analyze it", {})
        assert "file_read" in tools

    def test_suggest_tools_for_task_edit(self):
        tp = ToolPrompts()
        tools = tp.suggest_tools_for_task("edit the config file and update the version", {})
        assert "file_edit" in tools

    def test_suggest_tools_for_task_create(self):
        tp = ToolPrompts()
        tools = tp.suggest_tools_for_task("create a new python module", {})
        assert "file_write" in tools

    def test_suggest_tools_for_task_bash(self):
        tp = ToolPrompts()
        tools = tp.suggest_tools_for_task("run tests and install packages", {})
        assert "bash" in tools

    def test_suggest_tools_for_task_web(self):
        tp = ToolPrompts()
        tools = tp.suggest_tools_for_task("fetch the web page content", {})
        assert "web_fetch" in tools

    def test_suggest_tools_no_duplicates(self):
        tp = ToolPrompts()
        tools = tp.suggest_tools_for_task("read, edit and run the code", {})
        assert len(tools) == len(set(tools))  # 无重复


# ========== ContextPrompts ==========

class TestContextPrompts:
    def test_get_conversation_context_empty(self):
        cp = ContextPrompts()
        ctx = cp.get_conversation_context([])
        assert ctx == ""

    def test_get_conversation_context_with_responses(self):
        cp = ContextPrompts()
        ctx = cp.get_conversation_context(["resp1", "resp2"])
        assert "resp1" in ctx
        assert "resp2" in ctx

    def test_get_tool_execution_context_empty(self):
        cp = ContextPrompts()
        ctx = cp.get_tool_execution_context([])
        assert isinstance(ctx, str)

    def test_get_tool_execution_context_with_results(self):
        cp = ContextPrompts()
        results = [
            {"tool": "file_read", "status": "success", "output": "content"},
        ]
        ctx = cp.get_tool_execution_context(results)
        assert "file_read" in ctx
        assert "success" in ctx

    def test_build_context_summary(self):
        cp = ContextPrompts()
        summary = cp.build_context_summary(
            task="fix bug",
            conversation_history=["msg1"],
            tool_results=[{"tool": "bash", "status": "success", "output": "ok"}],
        )
        assert "fix bug" in summary
        assert "bash" in summary


# ========== MemoryPrompts ==========

class TestMemoryPrompts:
    def test_get_memory_context_prompt(self):
        mp = MemoryPrompts()
        prompt = mp.get_memory_context_prompt()
        assert isinstance(prompt, str)
        assert "context" in prompt.lower()

    def test_get_memory_retrieval_prompt(self):
        mp = MemoryPrompts()
        prompt = mp.get_memory_retrieval_prompt()
        assert "remember" in prompt.lower()

    def test_extract_relevant_info(self):
        mp = MemoryPrompts()
        conversation = [
            {"content": "We decided to use Python for this project"},
            {"content": "The architecture should follow MVC pattern"},
            {"content": "Let's use pytest for testing"},
        ]
        info = mp.extract_relevant_info(conversation, ["Python", "pytest"])
        assert len(info) > 0
        # 应该包含 Python 相关的消息
        assert any("Python" in i for i in info)

    def test_format_memories(self):
        mp = MemoryPrompts()
        memories = ["mem1", "mem2", "mem3"]
        formatted = mp.format_memories(memories)
        assert "mem1" in formatted
        assert "mem2" in formatted

    def test_format_memories_empty(self):
        mp = MemoryPrompts()
        formatted = mp.format_memories([])
        assert formatted == ""


# ========== PromptBuilder ==========

class TestPromptBuilder:
    def test_init(self):
        pb = PromptBuilder()
        assert pb.system_prompts is not None
        assert pb.tool_prompts is not None
        assert pb.memory_prompts is not None

    def test_build_system_prompt(self):
        pb = PromptBuilder()
        ctx = PromptContext(
            user_name="TestUser",
            task_description="testing",
            current_step=1,
            max_steps=5,
        )
        msg = pb.build_system_prompt(ctx)
        assert msg.type == "system"
        assert "TestUser" in msg.content
        assert "testing" in msg.content
        assert "1/5" in msg.content

    def test_build_system_prompt_minimal(self):
        pb = PromptBuilder()
        ctx = PromptContext()
        msg = pb.build_system_prompt(ctx)
        assert msg.type == "system"
        assert msg.content is not None

    def test_build_user_prompt_empty(self):
        pb = PromptBuilder()
        ctx = PromptContext()
        msg = pb.build_user_prompt([], ctx)
        assert msg.type == "user"

    def test_build_user_prompt_with_messages(self):
        pb = PromptBuilder()
        ctx = PromptContext()
        from src.claude_code_agent.models.message import UserMessage, AssistantMessage
        msgs = [
            UserMessage("hello"),
            AssistantMessage("hi there"),
        ]
        msg = pb.build_user_prompt(msgs, ctx)
        assert msg.type == "user"

    def test_build_tool_suggestion_prompt_empty(self):
        pb = PromptBuilder()
        ctx = PromptContext()
        result = pb.build_tool_suggestion_prompt([], ctx)
        assert result == ""

    def test_build_tool_suggestion_prompt_with_tools(self):
        pb = PromptBuilder()
        ctx = PromptContext()
        tools = [
            {"name": "file_read", "description": "Read files"},
            {"name": "bash", "description": "Run commands"},
        ]
        result = pb.build_tool_suggestion_prompt(tools, ctx)
        assert "file_read" in result
        assert "bash" in result

    def test_build_reflection_prompt(self):
        pb = PromptBuilder()
        reflection = {
            "summary": "Good execution",
            "strengths": ["fast", "accurate"],
            "areas_for_improvement": ["documentation"],
        }
        result = pb.build_reflection_prompt(reflection)
        assert "Good execution" in result
        assert "fast" in result
        assert "documentation" in result

    def test_build_reflection_prompt_minimal(self):
        pb = PromptBuilder()
        result = pb.build_reflection_prompt({})
        assert isinstance(result, str)


# ========== PromptContext ==========

class TestPromptContext:
    def test_defaults(self):
        ctx = PromptContext()
        assert ctx.user_id is None
        assert ctx.current_step == 0
        assert ctx.max_steps == 10
        assert ctx.context_data == {}
        assert ctx.max_message_length == 10000

    def test_to_dict(self):
        ctx = PromptContext(
            user_id="u1",
            session_id="s1",
            task_description="test",
        )
        d = ctx.to_dict()
        assert d["user_id"] == "u1"
        assert d["session_id"] == "s1"
        assert d["task_description"] == "test"
