"""
测试 config 模块 —— 配置类型、Settings、ConfigLoader
"""
import pytest
import json
import os
from pathlib import Path
from src.claude_code_agent.config.types import (
    ConfigType, LLMProviderConfig, AgentConfig, MemoryConfig, ToolConfig, Config,
)
from src.claude_code_agent.config.settings import Settings, SettingsManager
from src.claude_code_agent.config.loader import ConfigLoader


# ========== ConfigType ==========

class TestConfigType:
    def test_values(self):
        assert ConfigType.BASE.value == "base"
        assert ConfigType.DEVELOPMENT.value == "development"
        assert ConfigType.PRODUCTION.value == "production"


# ========== LLMProviderConfig ==========

class TestLLMProviderConfig:
    def test_defaults(self):
        pc = LLMProviderConfig(provider="anthropic", model="claude-sonnet-4")
        assert pc.provider == "anthropic"
        assert pc.model == "claude-sonnet-4"
        assert pc.max_tokens == 8192
        assert pc.temperature == 0.7
        assert pc.enable_streaming is True

    def test_custom_values(self):
        pc = LLMProviderConfig(
            provider="openai",
            model="gpt-4",
            max_tokens=4096,
            temperature=0.5,
            api_key="sk-test",
        )
        assert pc.api_key == "sk-test"
        assert pc.max_tokens == 4096
        assert pc.temperature == 0.5


# ========== AgentConfig ==========

class TestAgentConfig:
    def test_defaults(self):
        ac = AgentConfig()
        assert ac.system_prompt is not None
        assert ac.max_tool_uses == 20
        assert ac.max_iterations == 10

    def test_with_provider_config(self):
        ac = AgentConfig(
            provider="openai",
            model="gpt-4",
            temperature=0.3,
        )
        assert ac.provider_config.provider == "openai"
        assert ac.provider_config.model == "gpt-4"
        assert ac.provider_config.temperature == 0.3

    def test_to_dict(self):
        ac = AgentConfig(provider="anthropic")
        d = ac.to_dict()
        assert d["provider"] == "anthropic"
        assert "max_tool_uses" in d

    def test_name_property(self):
        ac = AgentConfig()
        assert ac.name is not None


# ========== MemoryConfig ==========

class TestMemoryConfig:
    def test_defaults(self):
        mc = MemoryConfig()
        assert mc.auto_memory is True
        assert mc.max_memories == 1000

    def test_custom(self):
        mc = MemoryConfig(auto_memory=False, max_memories=50)
        assert mc.auto_memory is False
        assert mc.max_memories == 50


# ========== ToolConfig ==========

class TestToolConfig:
    def test_defaults(self):
        tc = ToolConfig()
        assert tc.tools is None or tc.tools == []

    def test_registry_type(self):
        tc = ToolConfig(registry_type="local")
        assert tc.registry_type == "local"


# ========== Config ==========

class TestConfig:
    def test_defaults(self):
        c = Config()
        assert c.config_type == ConfigType.BASE
        assert c.agent is not None
        assert c.memory is not None
        assert c.tools is not None

    def test_from_dict_with_provider(self):
        data = {
            "config_type": "development",
            "agent": {
                "provider": "anthropic",
                "model": "claude-sonnet-4",
                "provider_config": {
                    "provider": "anthropic",
                    "model": "claude-sonnet-4",
                }
            }
        }
        c = Config.from_dict(data)
        assert c.config_type == ConfigType.DEVELOPMENT
        assert c.agent.provider_config.provider == "anthropic"

    def test_get_template(self):
        template = Config.get_template()
        assert isinstance(template, str)
        assert "agent" in template

    def test_validate(self):
        c = Config()
        errors = c.validate()
        assert isinstance(errors, list)

    def test_to_dict(self):
        c = Config()
        d = c.to_dict()
        assert "config_type" in d
        assert "agent" in d


# ========== Settings ==========

class TestSettings:
    def test_defaults(self):
        s = Settings()
        assert s.config_type == ConfigType.BASE
        assert s.agent_config is not None
        assert s.memory_config is not None

    def test_to_dict(self):
        s = Settings()
        d = s.to_dict()
        assert "agent" in d
        assert "memory" in d

    def test_from_dict(self):
        data = {
            "config_type": "development",
            "agent": {
                "provider": "openai",
                "model": "gpt-4",
                "provider_config": {"provider": "openai", "model": "gpt-4"}
            },
            "memory": {"auto_memory": True, "max_memories": 200},
            "tools": {},
        }
        s = Settings.from_dict(data)
        assert s.agent_config.provider_config.provider == "openai"
        assert s.memory_config.max_memories == 200


# ========== SettingsManager ==========

class TestSettingsManager:
    def test_init(self):
        mgr = SettingsManager(config_file=".claude/test_settings.json")
        assert mgr.config_file == ".claude/test_settings.json"
        assert mgr.config_file_path.name == "test_settings.json"

    def test_settings_raises_before_load(self):
        mgr = SettingsManager()
        with pytest.raises(RuntimeError, match="Not loaded"):
            _ = mgr.settings

    def test_get_value_with_default(self):
        mgr = SettingsManager()
        val = mgr.get_value("nonexistent.key", default=42)
        assert val == 42

    def test_validate_no_settings(self):
        mgr = SettingsManager()
        errors = mgr.validate()
        assert "No settings loaded" in errors

    def test_list_config_keys(self):
        mgr = SettingsManager()
        keys = mgr.list_config_keys()
        assert "config_type" in keys

    @pytest.mark.asyncio
    async def test_load_settings_from_env(self, monkeypatch, tmp_path):
        monkeypatch.setenv("CLAUDE_PROVIDER", "test_provider")
        monkeypatch.setenv("CLAUDE_MODEL", "test_model")
        config_file = tmp_path / "settings.json"
        config_file.write_text(json.dumps({
            "agent": {"provider_config": {"provider": "anthropic"}},
            "memory": {},
            "tools": {},
        }))
        mgr = SettingsManager(config_file=str(config_file))
        s = await mgr.load_settings(str(config_file))
        assert s.agent_config.provider_config.provider == "test_provider"
        assert s.agent_config.provider_config.model == "test_model"


# ========== ConfigLoader ==========

class TestConfigLoader:
    def test_find_config_file_not_found(self):
        path = ConfigLoader.find_config_file()
        # 当前测试目录下不太可能有配置文件
        assert path is None or path.exists() is False

    def test_load_from_file_not_exists(self):
        result = ConfigLoader.load_from_file(Path("/nonexistent/config.json"))
        assert result is None

    def test_load_from_env_none(self, monkeypatch):
        monkeypatch.delenv("CLAUDE_PROVIDER", raising=False)
        monkeypatch.delenv("CLAUDE_MODEL", raising=False)
        config = ConfigLoader.load_from_env()
        assert config is not None
        assert config.config_type == ConfigType.BASE

    def test_load_from_env_with_vars(self, monkeypatch):
        monkeypatch.setenv("CLAUDE_PROVIDER", "anthropic")
        monkeypatch.setenv("CLAUDE_MODEL", "claude-sonnet-4")
        monkeypatch.setenv("CLAUDE_API_KEY", "sk-test-key")
        config = ConfigLoader.load_from_env()
        assert config.agent.provider_config.provider == "anthropic"
        assert config.agent.provider_config.model == "claude-sonnet-4"
        assert config.agent.provider_config.api_key == "sk-test-key"

    def test_create_config_template(self, tmp_path):
        output = tmp_path / "test_template.json"
        result = ConfigLoader.create_config_template(str(output))
        assert result is True
        assert output.exists()

    def test_create_from_example(self, tmp_path):
        output = tmp_path / "example_settings.json"
        result = ConfigLoader.create_from_example(str(output))
        assert result is True
        assert output.exists()
