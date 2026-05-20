"""
测试 extensions 模块 —— Skills, RemoteTrigger, RemoteCommand, WebSocketClient
"""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from src.claude_code_agent.extensions.skills import (
    Skill, SkillConfig, SkillContext, SkillManager,
)
from src.claude_code_agent.extensions.remote import (
    RemoteTrigger, RemoteCommand, WebSocketClient,
)


# ========== Skill ==========

class TestSkillConfig:
    def test_defaults(self):
        sc = SkillConfig(name="test_skill")
        assert sc.name == "test_skill"
        assert sc.version == "1.0.0"
        assert sc.enabled is True

    def test_from_dict(self):
        data = {
            "name": "custom_skill",
            "version": "2.0.0",
            "enabled": False,
            "author": "tester",
        }
        sc = SkillConfig.from_dict(data)
        assert sc.name == "custom_skill"
        assert sc.version == "2.0.0"
        assert sc.enabled is False
        assert sc.author == "tester"


class TestSkillContext:
    def test_defaults(self):
        ctx = SkillContext(
            agent_runtime=MagicMock(),
            prompt="test prompt",
            config=SkillConfig(name="test"),
        )
        assert ctx.variables == {}
        assert ctx.executed is False
        assert ctx.prompt == "test prompt"

    def test_set_and_get_variable(self):
        ctx = SkillContext(
            agent_runtime=MagicMock(),
            prompt="test",
            config=SkillConfig(name="test"),
        )
        ctx.set_variable("key", "value")
        assert ctx.get_variable("key") == "value"
        assert ctx.get_variable("nonexistent", "default") == "default"

    def test_update_config(self):
        ctx = SkillContext(
            agent_runtime=MagicMock(),
            prompt="test",
            config=SkillConfig(name="base"),
        )
        ctx.update_config(name="updated", version="2.0")
        assert ctx.config.name == "updated"
        assert ctx.config.version == "2.0"

    def test_mark_executed(self):
        ctx = SkillContext(
            agent_runtime=MagicMock(),
            prompt="test",
            config=SkillConfig(name="test"),
        )
        assert ctx.executed is False
        ctx.mark_executed(result="success")
        assert ctx.executed is True
        assert ctx.result == "success"


class TestSkill:
    def test_init(self):
        skill = ConcreteSkill()
        assert skill.config.name == "concrete_skill"

    def test_get_name(self):
        skill = ConcreteSkill()
        assert skill.get_name() == "concrete_skill"

    def test_get_description(self):
        skill = ConcreteSkill()
        assert skill.get_description() == "A concrete skill for testing"

    def test_get_version(self):
        skill = ConcreteSkill()
        assert skill.get_version() == "1.0.0"

    def test_get_author(self):
        skill = ConcreteSkill()
        assert skill.get_author() == "tester"

    def test_get_priority(self):
        skill = ConcreteSkill()
        assert skill.get_priority() == 0

    def test_get_trigger_patterns(self):
        skill = ConcreteSkill()
        assert skill.get_trigger_patterns() == ["test"]

    def test_is_triggered(self):
        skill = ConcreteSkill()
        assert skill.is_triggered("this is a test prompt") is True
        assert skill.is_triggered("no match") is False

    @pytest.mark.asyncio
    async def test_execute(self):
        skill = ConcreteSkill()
        ctx = SkillContext(
            agent_runtime=MagicMock(),
            prompt="test",
            config=SkillConfig(name="test"),
        )
        result = await skill.execute(ctx)
        assert result == "executed"

    @pytest.mark.asyncio
    async def test_execute_with_hooks(self):
        skill = ConcreteSkill()
        hook_called = False

        async def my_hook(ctx):
            nonlocal hook_called
            hook_called = True

        ctx = SkillContext(
            agent_runtime=MagicMock(),
            prompt="test",
            config=SkillConfig(name="test"),
        )
        result = await skill._execute_with_hooks(ctx, my_hook)
        assert hook_called is True
        assert result is None


class ConcreteSkill(Skill):
    def _create_default_config(self):
        return SkillConfig(
            name="concrete_skill",
            description="A concrete skill for testing",
            version="1.0.0",
            author="tester",
            trigger_patterns=["test"],
        )

    async def execute(self, context: SkillContext):
        return "executed"


# ========== SkillManager ==========

class TestSkillManager:
    def test_init(self):
        mgr = SkillManager()
        assert mgr.skills == {}
        assert mgr.skill_classes == {}

    def test_register_and_create_skill(self):
        mgr = SkillManager()
        mgr.register_skill_class(ConcreteSkill)
        skill = mgr.create_skill_instance("concrete_skill")
        assert isinstance(skill, ConcreteSkill)
        assert skill.get_name() == "concrete_skill"

    def test_create_nonexistent(self):
        mgr = SkillManager()
        skill = mgr.create_skill_instance("nonexistent")
        assert skill is None

    def test_get_skill(self):
        mgr = SkillManager()
        mgr.register_skill_class(ConcreteSkill)
        mgr.create_skill_instance("concrete_skill")
        skill = mgr.get_skill("concrete_skill")
        assert skill is not None
        assert skill.get_name() == "concrete_skill"

    def test_get_skill_class(self):
        mgr = SkillManager()
        mgr.register_skill_class(ConcreteSkill)
        cls = mgr.get_skill_class("concrete_skill")
        assert cls is ConcreteSkill

    def test_list_skills(self):
        mgr = SkillManager()
        mgr.register_skill_class(ConcreteSkill)
        mgr.create_skill_instance("concrete_skill")
        skills = mgr.list_skills()
        assert len(skills) == 1
        assert skills[0]["name"] == "concrete_skill"

    def test_list_skill_classes(self):
        mgr = SkillManager()
        mgr.register_skill_class(ConcreteSkill)
        classes = mgr.list_skill_classes()
        assert "concrete_skill" in classes

    def test_enable_disable_skill(self):
        mgr = SkillManager()
        mgr.register_skill_class(ConcreteSkill)
        mgr.create_skill_instance("concrete_skill")
        assert mgr.enable_skill("concrete_skill") is True
        assert mgr.disable_skill("concrete_skill") is True
        assert mgr.disable_skill("nonexistent") is False

    def test_get_triggered_skills(self):
        mgr = SkillManager()
        mgr.register_skill_class(ConcreteSkill)
        mgr.create_skill_instance("concrete_skill")
        triggered = mgr.get_triggered_skills("this is a test trigger")
        assert len(triggered) == 1
        assert triggered[0].get_name() == "concrete_skill"

    def test_cleanup_all(self):
        mgr = SkillManager()
        mgr.register_skill_class(ConcreteSkill)
        mgr.create_skill_instance("concrete_skill")
        mgr.cleanup_all()
        assert mgr.skills == {}

    def test_register_duplicate(self):
        mgr = SkillManager()
        mgr.register_skill_class(ConcreteSkill)
        mgr.register_skill_class(ConcreteSkill)  # Should log warning, not raise
        assert len(mgr.skill_classes) == 1


# ========== RemoteTrigger ==========

class TestRemoteTrigger:
    @pytest.mark.asyncio
    async def test_trigger_event_success(self):
        trigger = RemoteTrigger(webhook_url="https://httpbin.org/post", timeout=10)
        with patch.object(trigger.client, 'post') as mock_post:
            mock_response = AsyncMock()
            mock_response.status_code = 200
            mock_response.content = b'{"status": "ok"}'
            mock_response.json = AsyncMock(return_value={"status": "ok"})
            mock_post.return_value = mock_response

            result = await trigger.trigger_event("test_event", {"key": "val"})
            assert result["status"] == "success"
            assert result["status_code"] == 200

    @pytest.mark.asyncio
    async def test_trigger_event_error(self):
        trigger = RemoteTrigger(webhook_url="https://httpbin.org/post", timeout=10)
        with patch.object(trigger.client, 'post') as mock_post:
            mock_response = AsyncMock()
            mock_response.status_code = 500
            mock_response.content = b''
            mock_post.return_value = mock_response

            result = await trigger.trigger_event("test_event")
            assert result["status"] == "error"

    @pytest.mark.asyncio
    async def test_close(self):
        trigger = RemoteTrigger(webhook_url="https://example.com")
        with patch.object(trigger.client, 'aclose') as mock_close:
            mock_close.return_value = None
            await trigger.close()
            mock_close.assert_called_once()


# ========== RemoteCommand ==========

class TestRemoteCommand:
    @pytest.mark.asyncio
    async def test_execute_command_success(self):
        cmd = RemoteCommand(server_url="https://api.test.com")
        with patch.object(cmd.client, 'post') as mock_post:
            mock_response = AsyncMock()
            mock_response.status_code = 200
            mock_response.content = b'{"result": "done"}'
            mock_response.json = AsyncMock(return_value={"result": "done"})
            mock_post.return_value = mock_response

            result = await cmd.execute_command("deploy", env="prod")
            assert result["status"] == "success"

    @pytest.mark.asyncio
    async def test_execute_function(self):
        cmd = RemoteCommand(server_url="https://api.test.com")
        with patch.object(cmd.client, 'post') as mock_post:
            mock_response = AsyncMock()
            mock_response.status_code = 200
            mock_response.content = b'{"result": 42}'
            mock_response.json = AsyncMock(return_value={"result": 42})
            mock_post.return_value = mock_response

            result = await cmd.execute_function("add", a=1, b=2)
            assert result["status"] == "success"


# ========== WebSocketClient ==========

class TestWebSocketClient:
    def test_init(self):
        client = WebSocketClient(url="ws://localhost:8080")
        assert client.url == "ws://localhost:8080"
        assert client._connected is False
        assert client._callbacks == {}

    def test_on_message_and_remove_callback(self):
        client = WebSocketClient(url="ws://localhost:8080")

        async def cb(data):
            pass

        client.on_message("test_event", cb)
        assert "test_event" in client._callbacks

        client.remove_callback("test_event")
        assert "test_event" not in client._callbacks
