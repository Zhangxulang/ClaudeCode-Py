"""Config Loader"""
import json
import os
from pathlib import Path
from typing import Optional, Dict, Any
from loguru import logger

from .types import Config, ConfigType
from .settings import Settings, SettingsManager


class ConfigLoader:
    """Config Loader"""

    # 配置文件搜索顺序
    CONFIG_SEARCH_ORDER = [
        ".claude/settings.json",
        "claude-code-agent.json",
        ".env",
        "config.json",
        "settings.json"
    ]

    @classmethod
    def find_config_file(cls) -> Optional[Path]:
        """查找配置文件"""
        # 从当前目录开始搜索
        for config_file in cls.CONFIG_SEARCH_ORDER:
            path = Path(config_file)
            if path.exists():
                logger.info(f"Found config file: {path}")
                return path

        # 检查环境变量
        env_config = os.getenv("CLAUDE_CONFIG_FILE")
        if env_config:
            path = Path(env_config)
            if path.exists():
                logger.info(f"Found config file from env: {path}")
                return path

        # 检查用户配置目录
        user_config_dir = Path.home() / ".claude-code-agent"
        for config_file in cls.CONFIG_SEARCH_ORDER:
            path = user_config_dir / config_file
            if path.exists():
                logger.info(f"Found config file: {path}")
                return path

        return None

    @classmethod
    def load_from_file(cls, file_path: Path) -> Optional[Config]:
        """从文件加载配置"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            return Config.from_dict(data)

        except json.JSONDecodeError as e:
            logger.error(f"❌ Invalid JSON in config file: {e}")
            return None
        except Exception as e:
            logger.error(f"❌ Failed to load config from {file_path}: {e}")
            return None

    @classmethod
    def load_from_env(cls) -> Optional[Config]:
        """从环境变量加载配置"""
        try:
            config = Config()

            # 从环境变量读取配置
            config_type = os.getenv("CLAUDE_CONFIG_TYPE")
            if config_type:
                config.config_type = ConfigType(config_type)

            # 从环境变量读取 LLM 配置
            if os.getenv("CLAUDE_PROVIDER"):
                config.agent.provider_config.provider = os.getenv("CLAUDE_PROVIDER")
            if os.getenv("CLAUDE_MODEL"):
                config.agent.provider_config.model = os.getenv("CLAUDE_MODEL")
            if os.getenv("CLAUDE_API_KEY"):
                config.agent.provider_config.api_key = os.getenv("CLAUDE_API_KEY")
            if os.getenv("CLAUDE_MAX_TOKENS"):
                config.agent.provider_config.max_tokens = int(os.getenv("CLAUDE_MAX_TOKENS"))
            if os.getenv("CLAUDE_TEMPERATURE"):
                config.agent.provider_config.temperature = float(os.getenv("CLAUDE_TEMPERATURE"))
            if os.getenv("CLAUDE_TOP_P"):
                config.agent.provider_config.top_p = float(os.getenv("CLAUDE_TOP_P"))

            # 从环境变量读取其他配置
            if os.getenv("CLAUDE_MAX_ITERATIONS"):
                config.agent.max_iterations = int(os.getenv("CLAUDE_MAX_ITERATIONS"))
            if os.getenv("CLAUDE_TIMEOUT"):
                config.agent.timeout = int(os.getenv("CLAUDE_TIMEOUT"))

            return config

        except Exception as e:
            logger.error(f"❌ Failed to load config from env: {e}")
            return None

    @classmethod
    def load_from_filesystem(cls, config_file: Optional[str] = None) -> Optional[Config]:
        """从文件系统加载配置"""
        # 使用指定的文件
        if config_file:
            path = Path(config_file)
            if not path.exists():
                logger.warning(f"Config file not found: {path}")
                return None
            return cls.load_from_file(path)

        # 查找配置文件
        config_path = cls.find_config_file()
        if config_path:
            return cls.load_from_file(config_path)

        # 从环境变量加载
        return cls.load_from_env()

    @classmethod
    def create_from_template(cls, output_path: str = ".claude/settings.json") -> bool:
        """从模板创建配置文件"""
        try:
            config = Config()

            # 确保目录存在
            output_path = Path(output_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)

            # 写入模板
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(config.get_template())

            logger.info(f"✅ Created config template: {output_path}")
            return True

        except Exception as e:
            logger.error(f"❌ Failed to create config template: {e}")
            return False

    @classmethod
    def create_from_example(cls, output_path: str = ".claude/settings.json") -> bool:
        """从示例创建配置文件"""
        try:
            # 创建示例配置
            config = Config(
                config_type=ConfigType.DEVELOPMENT,
                agent=AgentConfig(
                    provider_config=LLMProviderConfig(
                        provider="anthropic",
                        model="claude-sonnet-4-5-20251001",
                        max_tokens=8192,
                        temperature=0.7
                    )
                )
            )

            # 确保目录存在
            output_path = Path(output_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)

            # 写入配置
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(config.to_dict(), f, indent=2, ensure_ascii=False)

            logger.info(f"✅ Created example config: {output_path}")
            return True

        except Exception as e:
            logger.error(f"❌ Failed to create example config: {e}")
            return False
