"""
测试 tools 模块 —— Registry, Dispatcher, Executor, Permission, Hooks
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from src.claude_code_agent.tools.registry import ToolRegistry, ToolRegistration
from src.claude_code_agent.tools.dispatcher import ToolDispatcher
from src.claude_code_agent.tools.execution import ToolExecutor
from src.claude_code_agent.tools.permission import (
    ToolPermissionChecker, create_default_permission_checker,
    DEFAULT_PERMISSION_RULES, get_tool_permission_checker,
)
from src.claude_code_agent.tools.hooks import ToolHooks, CustomPreExecuteHook, CustomPostExecuteHook, CustomResultHandler
from src.claude_code_agent.tools.base import BaseTool, Tool
from src.claude_code_agent.models.tool import (
    ToolResult, ToolExecutionContext, ToolCall, ToolProgress, ToolExecutionStatus, ValidationResult,
)


# ========== Helper: 模拟工具 ==========

class MockTool(BaseTool):
    """模拟工具用于测试"""
    @property
    def name(self) -> str:
        return "mock_tool"

    @property
    def description(self) -> str:
        return "A mock tool for testing"

    async def execute(self, input_data: dict, context: ToolExecutionContext) -> ToolResult:
        return ToolResult.success(content="mock executed")


class FailingMockTool(BaseTool):
    @property
    def name(self) -> str:
        return "failing_tool"

    @property
    def description(self) -> str:
        return "A tool that fails"

    async def execute(self, input_data: dict, context: ToolExecutionContext) -> ToolResult:
        return ToolResult.failure("intentional failure")


# ========== ToolResult, ToolCall 等基本模型 ==========

class TestToolResult:
    def test_success(self):
        r = ToolResult.success(content="done")
        assert r.success is True
        assert r.content == "done"
        assert r.is_error is False

    def test_failure(self):
        r = ToolResult.failure("error occurred")
        assert r.success is False
        assert r.is_error is True
        assert "error" in str(r)

    def test_repr(self):
        r = ToolResult.success(content="ok")
        assert repr(r) is not None


class TestToolCall:
    def test_init(self):
        tc = ToolCall(id="call_1", name="bash", input={"cmd": "ls"})
        assert tc.id == "call_1"
        assert tc.name == "bash"
        assert tc.input == {"cmd": "ls"}

    def test_to_tool_use_block(self):
        tc = ToolCall(id="call_1", name="read", input={"path": "/tmp"})
        block = tc.to_tool_use_block()
        assert block.id == "call_1"
        assert block.name == "read"

    def test_from_dict(self):
        tc = ToolCall.from_dict({"id": "c1", "name": "write", "input": {"content": "hi"}})
        assert tc.id == "c1"
        assert tc.name == "write"

    def test_to_dict(self):
        tc = ToolCall(id="c1", name="test", input={"x": 1})
        d = tc.to_dict()
        assert d["id"] == "c1"
        assert d["name"] == "test"


class TestToolExecutionContext:
    def test_init(self):
        ctx = ToolExecutionContext(model="gpt-4", cwd="/home")
        assert ctx.model == "gpt-4"
        assert ctx.cwd == "/home"

    def test_add_message(self):
        ctx = ToolExecutionContext()
        msg = {"role": "user", "content": "hi"}
        ctx.add_message(msg)
        assert len(ctx.messages) == 1

    def test_to_dict(self):
        ctx = ToolExecutionContext()
        d = ctx.to_dict()
        assert "model" in d


class TestToolProgress:
    def test_init(self):
        p = ToolProgress(status=ToolExecutionStatus.RUNNING, message="processing", percentage=0.5)
        assert p.status == ToolExecutionStatus.RUNNING
        assert p.message == "processing"
        assert p.percentage == 0.5


class TestValidationResult:
    def test_success(self):
        r = ValidationResult.success()
        assert r.is_valid is True

    def test_failure(self):
        r = ValidationResult.failure("invalid input")
        assert r.is_valid is False
        assert r.message == "invalid input"
        assert r.error_code == 1


# ========== ToolRegistry ==========

class TestToolRegistry:
    def setup_method(self):
        ToolRegistry.clear()

    def test_singleton(self):
        r1 = ToolRegistry()
        r2 = ToolRegistry()
        assert r1 is r2

    def test_register_and_get(self):
        ToolRegistry.register("mock_tool", MockTool)
        tool = ToolRegistry.get("mock_tool")
        assert tool is not None
        assert tool.name == "mock_tool"

    def test_get_nonexistent(self):
        assert ToolRegistry.get("nonexistent") is None

    def test_unregister(self):
        ToolRegistry.register("mock_tool", MockTool)
        assert ToolRegistry.unregister("mock_tool") is True
        assert ToolRegistry.unregister("mock_tool") is False

    def test_list_tools(self):
        ToolRegistry.clear()
        ToolRegistry.register("tool_a", MockTool, priority=1)
        ToolRegistry.register("tool_b", MockTool, priority=2)
        tools = ToolRegistry.list_tools()
        assert "tool_a" in tools
        assert "tool_b" in tools

    def test_list_tool_classes(self):
        ToolRegistry.clear()
        ToolRegistry.register("mock", MockTool)
        classes = ToolRegistry.list_tool_classes()
        assert MockTool in classes

    def test_clear(self):
        ToolRegistry.register("mock_tool", MockTool)
        ToolRegistry.clear()
        assert ToolRegistry.list_tools() == []

    def test_register_with_priority(self):
        ToolRegistry.clear()
        ToolRegistry.register("low", MockTool, priority=1)
        ToolRegistry.register("high", MockTool, priority=10)
        tools = ToolRegistry.list_tools()
        # 应按优先级排序
        assert tools == ["low", "high"]

    def test_tool_registration_model(self):
        reg = ToolRegistration(tool_class=MockTool, priority=5, metadata={"key": "val"})
        assert reg.tool_class == MockTool
        assert reg.priority == 5
        assert reg.metadata == {"key": "val"}

    def test_as_decorator(self, monkeypatch):
        ToolRegistry.clear()
        # 模拟工具类注册
        ToolRegistry.register("decorated_tool", MockTool)
        assert ToolRegistry.get("decorated_tool") is not None


# ========== ToolDispatcher ==========

class TestToolDispatcher:
    def setup_method(self):
        ToolRegistry.clear()

    def test_init(self):
        d = ToolDispatcher()
        assert d.registry is not None

    @pytest.mark.asyncio
    async def test_dispatch_tool_not_found(self):
        d = ToolDispatcher()
        tc = ToolCall(id="c1", name="nonexistent", input={})
        ctx = ToolExecutionContext()
        result = await d.dispatch(tc, ctx)
        assert result.success is False
        assert "not found" in result.error_message

    @pytest.mark.asyncio
    async def test_dispatch_success(self):
        ToolRegistry.register("mock_tool", MockTool)
        d = ToolDispatcher()
        tc = ToolCall(id="c1", name="mock_tool", input={})
        ctx = ToolExecutionContext()
        result = await d.dispatch(tc, ctx)
        assert result.success is True

    @pytest.mark.asyncio
    async def test_dispatch_with_permission_denied(self):
        ToolRegistry.register("mock_tool", MockTool)
        checker = ToolPermissionChecker()
        checker.add_always_deny("mock_tool", "testing deny")
        d = ToolDispatcher(permission_checker=checker)
        tc = ToolCall(id="c1", name="mock_tool", input={})
        ctx = ToolExecutionContext()
        result = await d.dispatch(tc, ctx)
        assert result.success is False

    @pytest.mark.asyncio
    async def test_dispatch_with_hooks(self):
        ToolRegistry.register("mock_tool", MockTool)
        d = ToolDispatcher()
        hook_called = False

        async def pre_hook(tc, ctx):
            nonlocal hook_called
            hook_called = True

        d.add_pre_execute_handler(pre_hook)
        tc = ToolCall(id="c1", name="mock_tool", input={})
        ctx = ToolExecutionContext()
        await d.dispatch(tc, ctx)
        assert hook_called is True

    @pytest.mark.asyncio
    async def test_dispatch_batch(self):
        ToolRegistry.register("mock_tool", MockTool)
        d = ToolDispatcher()
        calls = [
            ToolCall(id="c1", name="mock_tool", input={}),
            ToolCall(id="c2", name="mock_tool", input={}),
        ]
        ctx = ToolExecutionContext()
        results = await d.dispatch_batch(calls, ctx)
        assert len(results) == 2
        assert all(r.success for r in results)

    def test_get_available_tools(self):
        ToolRegistry.clear()
        ToolRegistry.register("mock_tool", MockTool)
        d = ToolDispatcher()
        tools = d.get_available_tools()
        assert "mock_tool" in tools

    def test_get_tool_info(self):
        ToolRegistry.clear()
        ToolRegistry.register("mock_tool", MockTool)
        d = ToolDispatcher()
        info = d.get_tool_info("mock_tool")
        assert info is not None
        assert info["name"] == "mock_tool"
        assert d.get_tool_info("nonexistent") is None


# ========== ToolExecutor ==========

class TestToolExecutor:
    def setup_method(self):
        ToolRegistry.clear()

    @pytest.mark.asyncio
    async def test_execute_tool_not_found(self):
        executor = ToolExecutor()
        result = await executor.execute_tool("nonexistent", {})
        assert result.success is False

    @pytest.mark.asyncio
    async def test_execute_tool_success(self):
        ToolRegistry.register("mock_tool", MockTool)
        executor = ToolExecutor()
        result = await executor.execute_tool("mock_tool", {})
        assert result.success is True

    @pytest.mark.asyncio
    async def test_execute_tools_in_sequence(self):
        ToolRegistry.register("mock_tool", MockTool)
        executor = ToolExecutor()
        calls = [{"name": "mock_tool", "input": {}}, {"name": "mock_tool", "input": {}}]
        results = await executor.execute_tools_in_sequence(calls)
        assert len(results) == 2
        assert all(r.success for r in results)

    @pytest.mark.asyncio
    async def test_execute_tools_in_parallel(self):
        ToolRegistry.register("mock_tool", MockTool)
        executor = ToolExecutor()
        calls = [{"name": "mock_tool", "input": {}}, {"name": "mock_tool", "input": {}}]
        results = await executor.execute_tools_in_parallel(calls)
        assert len(results) == 2

    def test_create_execution_context(self):
        executor = ToolExecutor()
        ctx = executor.create_execution_context(cwd="/tmp", model="test-model")
        assert ctx.cwd == "/tmp"
        assert ctx.model == "test-model"


# ========== ToolPermissionChecker ==========

class TestToolPermissionChecker:
    def test_init(self):
        c = ToolPermissionChecker()
        assert c.always_allow == {}
        assert c.always_deny == {}

    @pytest.mark.asyncio
    async def test_check_always_allow(self):
        c = ToolPermissionChecker()
        c.add_always_allow("safe_tool", "safe")
        ctx = ToolExecutionContext()
        result = await c.check_permission("safe_tool", ctx)
        assert result.allowed is True

    @pytest.mark.asyncio
    async def test_check_always_deny(self):
        c = ToolPermissionChecker()
        c.add_always_deny("dangerous_tool", "danger")
        ctx = ToolExecutionContext()
        result = await c.check_permission("dangerous_tool", ctx)
        assert result.allowed is False

    @pytest.mark.asyncio
    async def test_check_always_ask(self):
        c = ToolPermissionChecker()
        c.add_always_ask("ask_tool", "ask user")
        ctx = ToolExecutionContext()
        result = await c.check_permission("ask_tool", ctx)
        assert result.allowed is False

    @pytest.mark.asyncio
    async def test_whitelist(self):
        c = ToolPermissionChecker()
        c.set_tool_whitelist(["allowed_tool"])
        ctx = ToolExecutionContext()
        r1 = await c.check_permission("allowed_tool", ctx)
        assert r1.allowed is True
        r2 = await c.check_permission("other_tool", ctx)
        assert r2.allowed is False

    @pytest.mark.asyncio
    async def test_default_allow(self):
        c = ToolPermissionChecker()
        ctx = ToolExecutionContext()
        result = await c.check_permission("any_tool", ctx)
        assert result.allowed is True

    def test_add_always_allow(self):
        c = ToolPermissionChecker()
        c.add_always_allow("tool", "reason")
        assert "tool" in c.always_allow

    def test_add_always_deny(self):
        c = ToolPermissionChecker()
        c.add_always_deny("tool", "reason")
        assert "tool" in c.always_deny

    def test_add_always_ask(self):
        c = ToolPermissionChecker()
        c.add_always_ask("tool", "reason")
        assert "tool" in c.always_ask

    def test_set_command_blacklist(self):
        c = ToolPermissionChecker()
        c.set_command_blacklist(["rm"])
        assert "rm" in c.command_blacklist


class TestCreateDefaultPermissionChecker:
    def test_default_rules_applied(self):
        c = create_default_permission_checker()
        assert "file_read" in c.always_allow
        assert "file_delete" in c.always_deny
        assert "bash" in c.always_ask

    def test_get_tool_permission_checker_singleton(self):
        c1 = get_tool_permission_checker()
        c2 = get_tool_permission_checker()
        assert c1 is c2


# ========== ToolHooks ==========

class TestToolHooks:
    @pytest.mark.asyncio
    async def test_pre_execute_hooks(self):
        hooks = ToolHooks()
        called = []

        async def hook(tc, ctx):
            called.append(tc.name)

        hooks.add_pre_execute_hook(hook)
        tc = ToolCall(id="c1", name="test", input={})
        ctx = ToolExecutionContext()
        await hooks.run_pre_execute_hooks(tc, ctx)
        assert called == ["test"]
        hooks.remove_pre_execute_hook(hook)
        assert hook not in hooks.pre_execute_hooks

    @pytest.mark.asyncio
    async def test_post_execute_hooks(self):
        hooks = ToolHooks()
        called = []

        async def hook(tc, result, ctx):
            called.append((tc.name, result.success))

        hooks.add_post_execute_hook(hook)
        tc = ToolCall(id="c1", name="test", input={})
        result = ToolResult.success(content="ok")
        ctx = ToolExecutionContext()
        await hooks.run_post_execute_hooks(tc, result, ctx)
        assert called == [("test", True)]

    @pytest.mark.asyncio
    async def test_result_handlers(self):
        hooks = ToolHooks()
        called = []

        async def handler(result, ctx):
            called.append(result.success)

        hooks.add_result_handler(handler)
        result = ToolResult.success(content="ok")
        ctx = ToolExecutionContext()
        await hooks.handle_result(result, ctx)
        assert called == [True]
        hooks.remove_result_handler(handler)
        assert handler not in hooks.result_handlers

    @pytest.mark.asyncio
    async def test_clear(self):
        hooks = ToolHooks()
        hooks.add_pre_execute_hook(lambda tc, ctx: None)
        hooks.add_post_execute_hook(lambda tc, r, ctx: None)
        hooks.clear()
        assert hooks.pre_execute_hooks == []
        assert hooks.post_execute_hooks == []


# ========== BaseTool ==========

class TestBaseTool:
    def test_default_properties(self):
        tool = MockTool()
        assert tool.name == "mock_tool"
        assert tool.description == "A mock tool for testing"
        assert tool.input_json_schema is None
        assert tool.input_zod_schema is None
        assert tool.strict is False
        assert tool.category is None
        assert tool.tags == []

    def test_set_progress(self):
        tool = MockTool()
        tool.set_progress(ToolExecutionStatus.RUNNING, "working", 50.0)
        progress = tool.get_progress()
        assert progress is not None
        assert progress.status == ToolExecutionStatus.RUNNING
        assert progress.message == "working"
        assert progress.percentage == 50.0

    @pytest.mark.asyncio
    async def test_get_execution_context(self):
        tool = MockTool()
        ctx = await tool.get_execution_context({"input": "data"})
        assert ctx is not None
        assert ctx.cwd == "/"

    @pytest.mark.asyncio
    async def test_validate_input_default(self):
        tool = MockTool()
        valid = await tool.validate_input({"test": "data"})
        assert valid is True


class TestFailingTool:
    @pytest.mark.asyncio
    async def test_execute_failure(self):
        tool = FailingMockTool()
        ctx = ToolExecutionContext()
        result = await tool.execute({}, ctx)
        assert result.success is False
        assert "failure" in result.error_message
