"""Config Handler"""
import json
import os
from typing import Optional, Dict, Any
from pathlib import Path
from loguru import logger

from ...config.settings import load_settings, Settings, SettingsManager


class ConfigHandler:
    """配置处理器"""

    def __init__(self):
        self.settings_manager = SettingsManager()

    def show_config(self, path: Optional[str] = None) -> Optional[Settings]:
        """显示当前配置"""
        settings = None

        if path:
            # 从指定路径加载
            try:
                settings = self.settings_manager.load_settings(path)
                logger.info(f"✅ Settings loaded from: {path}")
            except Exception as e:
                logger.error(f"❌ Failed to load settings from {path}: {e}")
                return None
        elif self.settings_manager.settings:
            # 使用已加载的设置
            settings = self.settings_manager.settings
            logger.info(f"✅ Settings loaded from: {self.settings_manager.config_file}")
        else:
            logger.warning("⚠️  No settings loaded. Using defaults.")

        if settings:
            # 显示配置摘要
            self._display_config(settings)

        return settings

    def show_all(self, path: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """显示所有配置"""
        settings = self.show_config(path)
        if not settings:
            return None

        return settings.to_dict()

    def get_value(self, key: str, path: Optional[str] = None) -> Optional[Any]:
        """获取配置值"""
        settings = self.show_config(path)
        if not settings:
            return None

        return getattr(settings, key, None)

    def set_value(
        self,
        key: str,
        value: Any,
        path: Optional[str] = None
    ) -> bool:
        """设置配置值"""
        settings = self.show_config(path)
        if not settings:
            logger.error(f"❌ No settings loaded. Use --path to specify config file.")
            return False

        try:
            # 设置值
            setattr(settings, key, value)

            # 保存设置
            if path:
                self.settings_manager.save_settings(path, settings)
                logger.info(f"✅ Settings saved to: {path}")
            else:
                self.settings_manager.save_current_settings(settings)
                logger.info(f"✅ Settings saved to current config file")

            return True

        except Exception as e:
            logger.error(f"❌ Failed to set value: {e}")
            return False

    def export_config(
        self,
        output_path: str,
        path: Optional[str] = None,
        format: str = "json"
    ) -> bool:
        """导出配置"""
        config_data = self.show_all(path)
        if not config_data:
            logger.error(f"❌ No config data to export")
            return False

        try:
            if format == "json":
                with open(output_path, 'w', encoding='utf-8') as f:
                    json.dump(config_data, f, indent=2, ensure_ascii=False)
            elif format == "yaml":
                try:
                    import yaml
                    with open(output_path, 'w', encoding='utf-8') as f:
                        yaml.dump(config_data, f, default_flow_style=False)
                except ImportError:
                    logger.error(f"❌ pyyaml not installed. Install with: pip install pyyaml")
                    return False
            else:
                logger.error(f"❌ Unsupported format: {format}")
                return False

            logger.info(f"✅ Config exported to: {output_path}")
            return True

        except Exception as e:
            logger.error(f"❌ Failed to export config: {e}")
            return False

    def import_config(
        self,
        input_path: str,
        output_path: Optional[str] = None,
        format: str = "json"
    ) -> bool:
        """导入配置"""
        try:
            if format == "json":
                with open(input_path, 'r', encoding='utf-8') as f:
                    config_data = json.load(f)
            elif format == "yaml":
                try:
                    import yaml
                    with open(input_path, 'r', encoding='utf-8') as f:
                        config_data = yaml.safe_load(f)
                except ImportError:
                    logger.error(f"❌ pyyaml not installed. Install with: pip install pyyaml")
                    return False
            else:
                logger.error(f"❌ Unsupported format: {format}")
                return False

            # 从数据创建设置
            settings = Settings()
            for key, value in config_data.items():
                if hasattr(settings, key):
                    setattr(settings, key, value)

            # 保存设置
            output_path = output_path or self.settings_manager.config_file
            self.settings_manager.save_settings(output_path, settings)

            logger.info(f"✅ Config imported from: {input_path}")
            return True

        except Exception as e:
            logger.error(f"❌ Failed to import config: {e}")
            return False

    def create_template(self, output_path: str) -> bool:
        """创建配置模板"""
        try:
            template = Settings.get_template()
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(template)
            logger.info(f"✅ Config template created at: {output_path}")
            return True
        except Exception as e:
            logger.error(f"❌ Failed to create template: {e}")
            return False

    def validate_config(self, path: Optional[str] = None) -> bool:
        """验证配置"""
        settings = self.show_config(path)
        if not settings:
            return False

        errors = []
        warnings = []

        # 验证必需字段
        required_fields = ["provider", "model"]
        for field in required_fields:
            if not hasattr(settings, field) or getattr(settings, field) is None:
                errors.append(f"Missing required field: {field}")

        # 验证值
        if hasattr(settings, "max_tokens") and settings.max_tokens <= 0:
            errors.append("max_tokens must be positive")

        if hasattr(settings, "temperature") and not -1 <= settings.temperature <= 2:
            errors.append("temperature must be between -1 and 2")

        if errors:
            for error in errors:
                logger.error(f"❌ {error}")
            return False

        if warnings:
            for warning in warnings:
                logger.warning(f"⚠️  {warning}")

        logger.info("✅ Config is valid")
        return True

    def _display_config(self, settings: Settings) -> None:
        """显示配置"""
        config_dict = settings.to_dict()

        # 创建配置面板
        from rich.panel import Panel
        from rich.table import Table

        # 基本信息
        table = Table(show_header=False, border_style="blue")
        table.add_column("Setting", style="cyan")
        table.add_column("Value", style="green")

        for key, value in config_dict.items():
            if not key.startswith("_"):
                table.add_row(key, str(value))

        Panel(table, title="Configuration").show()
