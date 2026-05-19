"""Agent Bootstrap"""
import asyncio
import os
from typing import Optional, Dict, Any
from loguru import logger

from ..config.settings import Settings, get_settings_manager
from ..tools.registry import ToolRegistry
from ..tools.dispatcher import ToolDispatcher
from ..tools.permission import get_tool_permission_checker
from ..agent.runtime import AgentRuntime, AgentConfig


class AgentBootstrap:
    """Agent Bootstrap 类"""

    def __init__(self, config_file: Optional[str] = None):
        self.config_file = config_file
        self.settings_manager = get_settings_manager()
        self.tool_registry = ToolRegistry.get()
        self.dispatcher = ToolDispatcher()
        self.permission_checker = get_tool_permission_checker()
        self.runtime: Optional[AgentRuntime] = None

    async def bootstrap(
        self,
        config: Optional[AgentConfig] = None
    ) -> AgentRuntime:
        """启动 Agent"""
        logger.info("🚀 Starting Agent bootstrap...")

        # 1. 加载配置
        if config:
            self._settings = config
        else:
            await self._load_settings()

        # 2. 初始化工具
        await self._initialize_tools()

        # 3. 设置权限
        await self._setup_permissions()

        # 4. 创建运行时
        self.runtime = AgentRuntime(self._settings)

        logger.info("✅ Agent bootstrap complete")
        return self.runtime

    async def _load_settings(self) -> None:
        """加载配置"""
        try:
            self._settings = await self.settings_manager.load_settings(self.config_file)
            logger.info(f"✅ Settings loaded from: {self.config_file}")
        except Exception as e:
            logger.warning(f"⚠️  Failed to load settings: {e}")
            logger.info("Using default configuration")
            self._settings = AgentConfig()

    async def _initialize_tools(self) -> None:
        """初始化工具"""
        logger.info("🔧 Initializing tools...")

        # 从配置获取工具名称
        tool_names = self._settings.tool_names
        if not tool_names:
            # 获取所有已注册的工具
            tool_names = [tool["name"] for tool in self.tool_registry.list_tools()]

        # 注册工具
        registered_tools = 0
        for tool_name in tool_names:
            tool_class = self.tool_registry.get_tool(tool_name)
            if tool_class:
                try:
                    tool_instance = tool_class()
                    self.dispatcher.register_tool_instance(tool_instance)
                    registered_tools += 1
                except Exception as e:
                    logger.warning(f"⚠️  Failed to register tool {tool_name}: {e}")

        logger.info(f"✅ Tools initialized: {registered_tools}/{len(tool_names)} registered")

    async def _setup_permissions(self) -> None:
        """设置权限"""
        logger.info("🔐 Setting up permissions...")

        # 从配置获取权限设置
        tool_whitelist = []
        command_blacklist = []

        # 根据配置设置权限
        if self._settings.enable_tools:
            # 设置工具白名单
            if self._settings.tool_names:
                tool_whitelist = self._settings.tool_names

            # 设置命令黑名单
            command_blacklist = self._settings.tools_config.command_blacklist

        # 应用权限设置
        if tool_whitelist:
            self.permission_checker.set_tool_whitelist(tool_whitelist)

        if command_blacklist:
            self.permission_checker.set_command_blacklist(command_blacklist)

        logger.info(f"✅ Permissions configured")

    def create_runtime(
        self,
        config: Optional[AgentConfig] = None
    ) -> AgentRuntime:
        """创建 Agent 运行时"""
        if config:
            self._settings = config
        elif not self._settings:
            self._settings = AgentConfig()

        return AgentRuntime(self._settings)

    async def validate_configuration(self) -> Dict[str, Any]:
        """验证配置"""
        logger.info("🔍 Validating configuration...")

        errors = []
        warnings = []

        # 验证配置文件
        if self.config_file:
            try:
                await self.settings_manager.load_settings(self.config_file)
            except Exception as e:
                errors.append(f"Config file error: {e}")

        # 验证配置数据
        if self._settings:
            # 验证 Provider
            if self._settings.agent.provider_config.provider not in [
                "anthropic", "openai", "ollama", "gemini", "openrouter",
                "deepseek", "zhipu"
            ]:
                errors.append(
                    f"Invalid provider: {self._settings.agent.provider_config.provider}"
                )

            # 验证参数
            if self._settings.agent.max_iterations <= 0 or self._settings.agent.max_iterations > 50:
                errors.append("Max iterations must be between 1 and 50")

            # 验证 Timeout
            if self._settings.agent.timeout <= 10 or self._settings.agent.timeout > 600:
                errors.append("Timeout must be between 10 and 600 seconds")

        # 验证工具
        tools = self.tool_registry.list_tools()
        if not tools:
            warnings.append("No tools registered")

        return {
            "valid": len(errors) == 0,
            "errors": errors,
            "warnings": warnings
        }

    def get_available_tools(self) -> List[Dict[str, Any]]:
        """获取可用工具列表"""
        return self.tool_registry.list_tools()

    def get_registered_tools(self) -> List[str]:
        """获取已注册工具名称"""
        return [tool["name"] for tool in self.tool_registry.list_tools()]

    def register_pre_hook(
        self,
        hook: callable,
        tool_name: Optional[str] = None
    ) -> None:
        """注册预执行钩子"""
        if tool_name:
            self.dispatcher.register_pre_execute_hook_for_tool(tool_name, hook)
        else:
            self.dispatcher.add_pre_execute_hook(hook)

    def register_post_hook(
        self,
        hook: callable,
        tool_name: Optional[str] = None
    ) -> None:
        """注册后执行钩子"""
        if tool_name:
            self.dispatcher.register_post_execute_hook_for_tool(tool_name, hook)
        else:
            self.dispatcher.add_post_execute_hook(hook)
