"""Settings Module"""
import os
import json
import asyncio
from pathlib import Path
from typing import Optional, Dict, Any, List
from loguru import logger

from .types import Config, ConfigType, AgentConfig, LLMProviderConfig, MemoryConfig, ToolConfig


class Settings:
    """Settings 类"""

    def __init__(
        self,
        config_file: Optional[str] = None,
        config_type: ConfigType = ConfigType.BASE,
        agent_config: Optional[AgentConfig] = None,
        memory_config: Optional[MemoryConfig] = None,
        tools_config: Optional[ToolConfig] = None
    ):
        self.config_file = config_file
        self.config_type = config_type
        self.agent_config = agent_config or AgentConfig()
        self.memory_config = memory_config or MemoryConfig()
        self.tools_config = tools_config or ToolConfig()

    @property
    def config_file_path(self) -> Path:
        """获取配置文件路径"""
        if self.config_file:
            return Path(self.config_file)
        return Path(".claude/settings.json")

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "config_type": self.config_type.value,
            "agent": self.agent_config.to_dict(),
            "memory": self.memory_config.model_dump(),
            "tools": self.tools_config.model_dump()
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Settings":
        """从字典创建"""
        config_type = ConfigType(data.get("config_type", "base"))

        # 从字典提取配置
        agent_data = data.get("agent", {})
        memory_data = data.get("memory", {})
        tools_data = data.get("tools", {})

        # 从环境变量覆盖配置（仅当环境变量实际存在时）
        if agent_data:
            agent_data.setdefault("provider_config", {})
            provider = os.getenv("CLAUDE_PROVIDER")
            if provider:
                agent_data["provider_config"]["provider"] = provider
            model = os.getenv("CLAUDE_MODEL")
            if model:
                agent_data["provider_config"]["model"] = model
            api_key = os.getenv("CLAUDE_API_KEY") or os.getenv("ANTHROPIC_API_KEY")
            if api_key:
                agent_data["provider_config"]["api_key"] = api_key

        agent_config = AgentConfig(**agent_data)
        memory_config = MemoryConfig(**memory_data)
        tools_config = ToolConfig(**tools_data)

        return cls(
            config_type=config_type,
            agent_config=agent_config,
            memory_config=memory_config,
            tools_config=tools_config
        )


class SettingsManager:
    """Settings Manager"""

    def __init__(self, config_file: Optional[str] = None):
        self.config_file = config_file or ".claude/settings.json"
        self._settings: Optional[Settings] = None
        self._lock = asyncio.Lock()

    @property
    def settings(self) -> Settings:
        """获取 Settings"""
        if self._settings is None:
            raise RuntimeError("Settings not loaded. Call load_settings() first.")
        return self._settings

    @property
    def config_file_path(self) -> Path:
        """获取配置文件路径"""
        return Path(self.config_file)

    async def load_settings(self, config_file: Optional[str] = None) -> Settings:
        """加载配置"""
        async with self._lock:
            # 优先使用传入的文件，其次使用配置的文件
            if config_file:
                file_path = Path(config_file)
            else:
                file_path = Path(self.config_file)

            # 加载 .env 文件（如果存在） - 从项目根目录或当前工作目录查找
            for env_path_candidate in [
                Path(__file__).parent.parent.parent.parent / ".env",  # 项目根目录
                Path.cwd() / ".env",  # 当前工作目录
            ]:
                if env_path_candidate.exists():
                    from dotenv import load_dotenv
                    load_dotenv(env_path_candidate)
                    logger.info(f"✅ Loaded .env from: {env_path_candidate}")
                    break

            # 检查文件是否存在
            if not file_path.exists():
                logger.info(f"Config file not found: {file_path}")
                logger.info("Using default configuration")

                self._settings = Settings()
                return self._settings

            # 读取文件
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                self._settings = Settings.from_dict(data)
                logger.info(f"✅ Settings loaded from: {file_path}")
                return self._settings

            except json.JSONDecodeError as e:
                logger.error(f"❌ Invalid JSON in config file: {e}")
                raise
            except Exception as e:
                logger.error(f"❌ Failed to load settings: {e}")
                raise

    async def save_settings(
        self,
        config_file: Optional[str] = None,
        settings: Optional[Settings] = None
    ) -> bool:
        """保存配置"""
        async with self._lock:
            if settings:
                self._settings = settings
            else:
                settings = self._settings

            if not settings:
                logger.error("❌ No settings to save")
                return False

            # 优先使用传入的文件，其次使用配置的文件
            file_path = Path(config_file or self.config_file)

            # 创建父目录
            file_path.parent.mkdir(parents=True, exist_ok=True)

            # 写入文件
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(settings.to_dict(), f, indent=2, ensure_ascii=False)

                logger.info(f"✅ Settings saved to: {file_path}")
                return True

            except Exception as e:
                logger.error(f"❌ Failed to save settings: {e}")
                return False

    async def save_current_settings(self, settings: Settings) -> bool:
        """保存当前设置"""
        return await self.save_settings(settings=settings)

    async def reset_to_defaults(self) -> Settings:
        """重置为默认配置"""
        self._settings = Settings()
        return self._settings

    def get_value(self, key: str, default: Any = None) -> Any:
        """获取配置值"""
        try:
            keys = key.split(".")
            value = self._settings

            for k in keys:
                value = getattr(value, k, default)

            return value if value is not None else default

        except AttributeError:
            return default

    def set_value(self, key: str, value: Any) -> bool:
        """设置配置值"""
        try:
            keys = key.split(".")
            config_obj = self._settings

            # 导航到配置对象
            for k in keys[:-1]:
                config_obj = getattr(config_obj, k)

            # 设置最后一个键的值
            last_key = keys[-1]
            setattr(config_obj, last_key, value)

            return True

        except AttributeError:
            return False

    def validate(self) -> List[str]:
        """验证配置"""
        if not self._settings:
            return ["No settings loaded"]

        return self._settings.validate()

    def list_config_keys(self) -> List[str]:
        """列出所有配置键"""
        return ["config_type", "agent", "memory", "tools"]

    def get_agent_config(self) -> AgentConfig:
        """获取 Agent 配置"""
        return self._settings.agent_config

    def get_llm_config(self) -> LLMProviderConfig:
        """获取 LLM 配置"""
        return self._settings.agent.provider_config

    def get_memory_config(self) -> MemoryConfig:
        """获取 Memory 配置"""
        return self._settings.memory_config

    def get_tool_config(self) -> ToolConfig:
        """获取 Tool 配置"""
        return self._settings.tools_config


# 全局单例
_settings_manager: Optional[SettingsManager] = None


def get_settings_manager() -> SettingsManager:
    """获取全局 Settings Manager"""
    global _settings_manager
    if _settings_manager is None:
        _settings_manager = SettingsManager()
    return _settings_manager


def load_settings(config_file: Optional[str] = None) -> Settings:
    """加载配置"""
    manager = get_settings_manager()
    return asyncio.run(manager.load_settings(config_file))


def get_settings() -> Settings:
    """获取当前 Settings"""
    manager = get_settings_manager()
    return manager.settings
