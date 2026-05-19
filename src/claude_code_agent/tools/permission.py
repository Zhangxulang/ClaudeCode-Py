"""Tool 权限检查"""
from typing import Any, Dict, List, Optional
from loguru import logger

from .base import ToolExecutionContext, ToolResult
from ..models.permission import PermissionResult


class ToolPermissionChecker:
    """Tool 权限检查器"""

    def __init__(self):
        # 全局规则
        self.always_allow: Dict[str, str] = {}
        self.always_deny: Dict[str, str] = {}
        self.always_ask: Dict[str, str] = {}

        # 白名单
        self.tool_whitelist: List[str] = []
        self.command_blacklist: List[str] = []

    def add_always_allow(self, tool_name: str, reason: str = "") -> None:
        """添加总是允许的工具"""
        self.always_allow[tool_name] = reason
        logger.debug(f"✅ Added always-allow rule: {tool_name}")

    def add_always_deny(self, tool_name: str, reason: str = "") -> None:
        """添加总是禁止的工具"""
        self.always_deny[tool_name] = reason
        logger.warning(f"🚫 Added always-deny rule: {tool_name}")

    def add_always_ask(self, tool_name: str, reason: str = "") -> None:
        """添加总是询问的工具"""
        self.always_ask[tool_name] = reason
        logger.info(f"❓ Added always-ask rule: {tool_name}")

    def set_tool_whitelist(self, tools: List[str]) -> None:
        """设置工具白名单（白名单外的工具都禁止）"""
        self.tool_whitelist = tools
        logger.info(f"📝 Tool whitelist: {tools}")

    def set_command_blacklist(self, commands: List[str]) -> None:
        """设置命令黑名单（包含黑名单命令的工具禁止）"""
        self.command_blacklist = commands
        logger.warning(f"⚠️  Command blacklist: {commands}")

    async def check_permission(
        self,
        tool_name: str,
        context: ToolExecutionContext
    ) -> PermissionResult:
        """检查工具权限"""
        logger.debug(f"🔐 Checking permission for tool: {tool_name}")

        # 1. 检查 always allow
        if tool_name in self.always_allow:
            reason = self.always_allow[tool_name]
            logger.debug(f"✅ Tool allowed (always): {tool_name} - {reason}")
            return PermissionResult(allowed=True, reason=reason)

        # 2. 检查 always deny
        if tool_name in self.always_deny:
            reason = self.always_deny[tool_name]
            logger.warning(f"🚫 Tool denied (always): {tool_name} - {reason}")
            return PermissionResult(allowed=False, reason=reason, interactive=False)

        # 3. 检查 always ask
        if tool_name in self.always_ask:
            reason = self.always_ask[tool_name]
            logger.info(f"❓ Tool needs user permission: {tool_name} - {reason}")
            return ToolResult.failure(
                f"User permission required for: {tool_name}",
                error_code=403,
                interactive=True
            )

        # 4. 检查白名单（如果有）
        if self.tool_whitelist:
            if tool_name not in self.tool_whitelist:
                logger.warning(f"🚫 Tool not in whitelist: {tool_name}")
                return PermissionResult(allowed=False, reason=f"Tool not in whitelist: {tool_name}", interactive=False)

        # 5. 检查黑名单命令（针对 bash 工具）
        if tool_name == "bash":
            await self._check_bash_commands(context)

        # 6. 自动检查
        auto_result = await self._auto_check_permission(tool_name, context)
        if not auto_result.allowed:
            return auto_result

        # 7. 默认允许
        logger.debug(f"✅ Tool allowed by default: {tool_name}")
        return PermissionResult(allowed=True, reason=f"Permission granted for: {tool_name}")

    async def _check_bash_commands(
        self,
        context: ToolExecutionContext
    ) -> None:
        """检查 Bash 命令黑名单"""
        # 这里可以添加更复杂的命令检查逻辑
        # 例如：检查具体命令是否在黑名单中

        if hasattr(context, 'messages') and context.messages:
            # 从消息历史中提取命令
            for msg in reversed(context.messages):
                if hasattr(msg, 'type') and msg.type == "user":
                    content = msg.content if isinstance(msg.content, str) else ""
                    # 检查是否包含黑名单命令
                    for command in self.command_blacklist:
                        if command in content:
                            logger.warning(f"🚫 Command blacklisted: {command}")
                            return

    async def _auto_check_permission(
        self,
        tool_name: str,
        context: ToolExecutionContext
    ) -> ToolResult:
        """自动检查权限"""
        # 默认允许
        return PermissionResult(allowed=True, reason=f"Auto-granted permission for: {tool_name}")


class CommandBlacklistChecker:
    """命令黑名单检查器"""

    def __init__(self, blacklist: List[str]):
        self.blacklist = blacklist

    def is_command_blacklisted(self, command: str) -> bool:
        """检查命令是否在黑名单中"""
        # 检查完整命令
        if command in self.blacklist:
            return True

        # 检查命令是否包含黑名单内容
        for item in self.blacklist:
            if item in command:
                return True

        return False


# 单例实例
_checker_instance: Optional[ToolPermissionChecker] = None


def get_tool_permission_checker() -> ToolPermissionChecker:
    """获取权限检查器单例"""
    global _checker_instance
    if _checker_instance is None:
        _checker_instance = ToolPermissionChecker()
    return _checker_instance


# 预定义的权限规则
DEFAULT_PERMISSION_RULES = {
    "always_allow": {
        "file_read": "Always allowed file reading",
        "config_get": "Always allowed config access",
    },
    "always_deny": {
        "file_delete": "Always denied file deletion",
        "file_overwrite": "Always denied file overwriting",
        "system_shell": "Always denied system shell access",
    },
    "always_ask": {
        "file_write": "Always ask before writing files",
        "bash": "Always ask before executing commands",
    },
}


def create_default_permission_checker() -> ToolPermissionChecker:
    """创建默认权限检查器"""
    checker = ToolPermissionChecker()

    # 添加预定义规则
    for tool_name, reason in DEFAULT_PERMISSION_RULES.get("always_allow", {}).items():
        checker.add_always_allow(tool_name, reason)

    for tool_name, reason in DEFAULT_PERMISSION_RULES.get("always_deny", {}).items():
        checker.add_always_deny(tool_name, reason)

    for tool_name, reason in DEFAULT_PERMISSION_RULES.get("always_ask", {}).items():
        checker.add_always_ask(tool_name, reason)

    return checker
