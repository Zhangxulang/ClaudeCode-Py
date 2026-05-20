"""权限相关类型定义"""
from typing import Any, Dict, Set, Callable, Protocol, Optional, List, runtime_checkable
from pydantic import BaseModel,Field
from enum import Enum

from .tool import ToolExecutionContext



class PermissionMode(str, Enum):
    """权限模式"""
    DEFAULT = "default"
    BYPASS = "bypass"
    ASK = "ask"


class PermissionResult(BaseModel):
    """权限结果"""
    allowed: bool = Field(description="是否允许")
    reason: Optional[str] = Field(default=None, description="拒绝原因")
    interactive: bool = Field(default=False, description="是否需要交互")

    @classmethod
    def allowed(cls, reason: Optional[str] = None) -> "PermissionResult":
        """允许"""
        return cls(allowed=True, reason=reason)

    @classmethod
    def denied(cls, reason: str, interactive: bool = False) -> "PermissionResult":
        """拒绝"""
        return cls(allowed=False, reason=reason, interactive=interactive)

    def __bool__(self) -> bool:
        return self.allowed


class ToolPermissionRules(BaseModel):
    """工具权限规则"""
    allow: Set[str] = Field(default_factory=set, description="允许的工具列表")
    deny: Set[str] = Field(default_factory=set, description="禁止的工具列表")
    ask: Set[str] = Field(default_factory=set, description="需要询问的工具列表")


class ToolPermissionContext:
    """工具权限上下文"""
    def __init__(
        self,
        mode: PermissionMode = PermissionMode.DEFAULT,
        additional_working_directories: Optional[Dict[str, Any]] = None,
        always_allow_rules: Optional[ToolPermissionRules] = None,
        always_deny_rules: Optional[ToolPermissionRules] = None,
        always_ask_rules: Optional[ToolPermissionRules] = None,
        is_bypass_permissions_mode_available: bool = False,
        cwd: str = "/",
        messages: Optional[List[Any]] = None,
    ):
        self.mode = mode
        self.additional_working_directories = additional_working_directories or {}
        self.always_allow_rules = always_allow_rules or ToolPermissionRules()
        self.always_deny_rules = always_deny_rules or ToolPermissionRules()
        self.always_ask_rules = always_ask_rules or ToolPermissionRules()
        self.is_bypass_permissions_mode_available = is_bypass_permissions_mode_available
        self.cwd = cwd
        self.messages = messages or []

    def get_model(self) -> str:
        """获取当前模型"""
        # 从消息历史中提取最后一个 assistant 消息中的模型信息
        for msg in reversed(self.messages):
            if hasattr(msg, 'message'):
                content = msg.message.get('content', [])
                if isinstance(content, list):
                    for block in content:
                        if hasattr(block, 'name') and block.name:
                            return block.name

        # 默认使用默认模型
        from claude_code_agent.config.settings import get_settings
        try:
            return get_settings().model
        except:
            return "claude-sonnet-4"

    def get_tool_permissions(self, tool_name: str) -> ToolPermissionRules:
        """获取工具权限规则"""
        return ToolPermissionRules(
            allow=self.always_allow_rules.allow,
            deny=self.always_deny_rules.deny,
            ask=self.always_ask_rules.ask
        )

    def can_use_tool(self, tool_name: str) -> PermissionResult:
        """检查是否可以使用工具"""
        permissions = self.get_tool_permissions(tool_name)

        # 检查 always allow
        if tool_name in permissions.allow:
            return PermissionResult.allowed(f"Always allowed: {tool_name}")

        # 检查 always deny
        if tool_name in permissions.deny:
            return PermissionResult.denied(f"Always denied: {tool_name}", interactive=False)

        # 检查 always ask
        if tool_name in permissions.ask:
            return PermissionResult.denied(f"User permission required for: {tool_name}", interactive=True)

        # 根据模式决定
        if self.mode == PermissionMode.BYPASS:
            return PermissionResult.allowed(f"Bypass mode: {tool_name}")

        if self.mode == PermissionMode.ASK:
            return PermissionResult.denied(f"Ask mode: {tool_name}", interactive=True)

        # 默认：自动判断
        import asyncio
        return asyncio.run(self._auto_check_permission(tool_name))

    async def _auto_check_permission(self, tool_name: str) -> PermissionResult:
        """自动检查权限"""
        # 这里可以添加更复杂的权限检查逻辑
        # 例如：检查文件路径、命令白名单等

        # 默认允许
        return PermissionResult.allowed(f"Auto approved: {tool_name}")

    def to_dict(self) -> dict:
        """转换为字典"""
        return self.model_dump()


# 权限检查接口
@runtime_checkable
class PermissionChecker(Protocol):
    """权限检查接口"""

    async def check_permission(
        self,
        tool_name: str,
        context: ToolExecutionContext
    ) -> PermissionResult:
        """检查工具权限"""
        ...


def create_permission_context(
    mode: Optional[PermissionMode] = None,
    **kwargs
) -> ToolPermissionContext:
    """创建权限上下文"""
    return ToolPermissionContext(
        mode=mode or PermissionMode.DEFAULT,
        **kwargs
    )
