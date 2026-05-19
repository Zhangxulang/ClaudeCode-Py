"""Debug Handler"""
import sys
import traceback
from typing import Optional
from loguru import logger

from ...config.settings import Settings, SettingsManager


class DebugHandler:
    """调试处理器"""

    def __init__(self):
        self.settings_manager = SettingsManager()

    def show_settings(self, path: Optional[str] = None) -> bool:
        """显示设置详情"""
        try:
            if path:
                settings = self.settings_manager.load_settings(path)
            elif self.settings_manager.settings:
                settings = self.settings_manager.settings
            else:
                logger.error("❌ No settings loaded")
                return False

            # 显示设置
            config_dict = settings.to_dict()
            logger.info("Settings:")
            for key, value in config_dict.items():
                logger.info(f"  {key}: {value}")

            return True

        except Exception as e:
            logger.error(f"❌ Failed to show settings: {e}")
            return False

    def list_providers(self) -> list:
        """列出可用的 LLM Providers"""
        from ...providers.base import ProviderFactory

        return ProviderFactory.list_providers()

    def list_models(self, provider: str) -> list:
        """列出指定 Provider 的模型"""
        from ...providers.base import ProviderFactory

        try:
            # 注意：实际实现需要查询 API 获取模型列表
            # 这里返回模拟数据
            return [
                "claude-sonnet-4-5-20251001",
                "claude-opus-4.7-20250416",
                "claude-haiku-4-20250314"
            ]
        except Exception as e:
            logger.error(f"❌ Failed to list models: {e}")
            return []

    def show_logs(self, level: str = "INFO", path: Optional[str] = None) -> bool:
        """显示日志"""
        if path:
            logger.add(path, level=level)
            logger.info(f"✅ Logging to: {path}")
        else:
            logger.info(f"Log level: {level}")

        return True

    def show_versions(self) -> bool:
        """显示版本信息"""
        import importlib.metadata

        try:
            # 获取包版本
            package_name = "claude-code-agent"
            version = importlib.metadata.version(package_name)

            # 获取依赖版本
            dependencies = ["anthropic", "openai", "pydantic", "typer", "httpx"]

            logger.info("Versions:")
            logger.info(f"  {package_name}: {version}")

            for dep in dependencies:
                try:
                    dep_version = importlib.metadata.version(dep)
                    logger.info(f"  {dep}: {dep_version}")
                except importlib.metadata.PackageNotFoundError:
                    logger.warning(f"  {dep}: not installed")

            return True

        except Exception as e:
            logger.error(f"❌ Failed to show versions: {e}")
            return False

    def show_dependencies(self) -> list:
        """显示依赖列表"""
        import importlib.metadata

        dependencies = []

        try:
            for dist in importlib.metadata.distributions():
                if dist.metadata["Name"].startswith("claude-code-"):
                    dependencies.append({
                        "name": dist.metadata["Name"],
                        "version": dist.version,
                        "path": str(dist.locate_file(""))
                    })
        except Exception as e:
            logger.error(f"❌ Failed to list dependencies: {e}")

        return dependencies

    def show_structure(self, root: str = ".") -> bool:
        """显示项目结构"""
        try:
            import os
            from pathlib import Path

            path = Path(root)
            if not path.exists():
                logger.error(f"❌ Path not found: {root}")
                return False

            # 显示目录结构
            logger.info(f"\nProject structure: {root}/")
            logger.info("─" * 50)

            for item in sorted(path.rglob("*")):
                if item.is_dir():
                    logger.info(f"📁 {item.relative_to(root)}/")
                elif item.is_file():
                    logger.info(f"📄 {item.relative_to(root)}")

            return True

        except Exception as e:
            logger.error(f"❌ Failed to show structure: {e}")
            return False

    async def test_provider(self, provider: str, model: str) -> bool:
        """测试 Provider 连接"""
        from ...providers.base import ProviderFactory
        from ...providers import LLMProviderConfig

        try:
            logger.info(f"Testing {provider} provider...")

            config = LLMProviderConfig(
                provider_name=provider,
                model=model,
                api_key="test_key"  # 模拟 API key
            )

            provider_instance = ProviderFactory.create(provider, config)

            # 检查是否可用
            if await provider_instance.is_available():
                logger.info(f"✅ {provider} provider is available")
                logger.info(f"   Model: {model}")
                return True
            else:
                logger.warning(f"⚠️  {provider} provider is not available")
                return False

        except Exception as e:
            logger.error(f"❌ Failed to test provider: {e}")
            logger.debug(traceback.format_exc())
            return False

    def set_log_level(self, level: str) -> bool:
        """设置日志级别"""
        try:
            import logging

            log_levels = {
                "DEBUG": logging.DEBUG,
                "INFO": logging.INFO,
                "WARNING": logging.WARNING,
                "ERROR": logging.ERROR,
                "CRITICAL": logging.CRITICAL
            }

            if level.upper() not in log_levels:
                logger.error(f"❌ Invalid log level: {level}")
                return False

            # 设置日志级别
            logger.remove()
            logger.add(
                sys.stderr,
                level=level.upper(),
                format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <level>{message}</level>"
            )

            logger.info(f"✅ Log level set to: {level}")
            return True

        except Exception as e:
            logger.error(f"❌ Failed to set log level: {e}")
            return False
