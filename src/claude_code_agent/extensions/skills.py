"""Skills Extension"""
import asyncio
from typing import Any, Dict, List, Optional, Callable
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from loguru import logger

from ..agent.runtime import AgentRuntime, AgentConfig


@dataclass
class SkillConfig:
    """Skill 配置"""
    name: str
    description: str = ""
    version: str = "1.0.0"
    author: str = "Unknown"
    enabled: bool = True
    priority: int = 0
    trigger_patterns: List[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SkillConfig":
        """从字典创建"""
        return cls(
            name=data.get("name", ""),
            description=data.get("description", ""),
            version=data.get("version", "1.0.0"),
            author=data.get("author", "Unknown"),
            enabled=data.get("enabled", True),
            priority=data.get("priority", 0),
            trigger_patterns=data.get("trigger_patterns", [])
        )


@dataclass
class SkillContext:
    """Skill 执行上下文"""
    # 上下文信息
    agent_runtime: AgentRuntime
    prompt: str
    config: SkillConfig

    # 消息和变量（带默认值）
    messages: List[Any] = field(default_factory=list)
    variables: Dict[str, Any] = field(default_factory=dict)

    # 执行状态
    executed: bool = False
    result: Optional[Any] = None
    error: Optional[str] = None

    # 工具
    tools: List[Any] = field(default_factory=list)

    def set_variable(self, key: str, value: Any) -> None:
        """设置变量"""
        self.variables[key] = value

    def get_variable(self, key: str, default: Any = None) -> Any:
        """获取变量"""
        return self.variables.get(key, default)

    def update_config(self, **kwargs) -> None:
        """更新配置"""
        for key, value in kwargs.items():
            if hasattr(self.config, key):
                setattr(self.config, key, value)

    def mark_executed(self, result: Any = None) -> None:
        """标记为已执行"""
        self.executed = True
        self.result = result


class Skill(ABC):
    """Skill 抽象基类"""

    def __init__(self, config: Optional[SkillConfig] = None):
        self.config = config or self._create_default_config()
        self.enabled = self.config.enabled

    @abstractmethod
    def _create_default_config(self) -> SkillConfig:
        """创建默认配置（子类实现）"""
        pass

    @abstractmethod
    async def execute(self, context: SkillContext) -> Any:
        """执行 Skill（子类实现）"""
        pass

    def is_triggered(self, prompt: str) -> bool:
        """检查是否触发"""
        if not self.config.trigger_patterns:
            return True

        prompt_lower = prompt.lower()
        for pattern in self.config.trigger_patterns:
            if pattern.lower() in prompt_lower:
                return True

        return False

    def get_name(self) -> str:
        """获取名称"""
        return self.config.name

    def get_description(self) -> str:
        """获取描述"""
        return self.config.description

    def get_version(self) -> str:
        """获取版本"""
        return self.config.version

    def get_author(self) -> str:
        """获取作者"""
        return self.config.author

    def get_priority(self) -> int:
        """获取优先级"""
        return self.config.priority

    def get_trigger_patterns(self) -> List[str]:
        """获取触发模式"""
        return self.config.trigger_patterns

    async def _execute_with_hooks(
        self,
        context: SkillContext,
        hook: Callable,
        *args,
        **kwargs
    ) -> Any:
        """执行钩子"""
        try:
            if asyncio.iscoroutinefunction(hook):
                return await hook(context, *args, **kwargs)
            else:
                return hook(context, *args, **kwargs)
        except Exception as e:
            logger.error(f"❌ Hook execution error: {e}")
            raise

    def cleanup(self) -> None:
        """清理资源（子类实现）"""
        pass


class CodeAnalysisSkill(Skill):
    """代码分析 Skill"""

    def _create_default_config(self) -> SkillConfig:
        return SkillConfig(
            name="code_analysis",
            description="Analyze code for issues and improvements",
            trigger_patterns=["analyze", "review", "check"]
        )

    async def execute(self, context: SkillContext) -> Dict[str, Any]:
        """分析代码"""
        logger.info(f"🔍 Executing code analysis skill")

        result = {
            "skill": self.config.name,
            "status": "completed",
            "findings": []
        }

        # 这里可以实现实际的代码分析逻辑
        # 示例：分析代码模式、潜在问题等

        context.mark_executed(result)
        return result


class CodeRefactorSkill(Skill):
    """代码重构 Skill"""

    def _create_default_config(self) -> SkillConfig:
        return SkillConfig(
            name="code_refactor",
            description="Refactor code for better quality",
            trigger_patterns=["refactor", "optimize", "improve"]
        )

    async def execute(self, context: SkillContext) -> Dict[str, Any]:
        """重构代码"""
        logger.info(f"🔨 Executing code refactor skill")

        result = {
            "skill": self.config.name,
            "status": "completed",
            "changes": []
        }

        # 这里可以实现实际的重构逻辑

        context.mark_executed(result)
        return result


class DocumentationSkill(Skill):
    """文档生成 Skill"""

    def _create_default_config(self) -> SkillConfig:
        return SkillConfig(
            name="documentation",
            description="Generate and update documentation",
            trigger_patterns=["doc", "document", "comment"]
        )

    async def execute(self, context: SkillContext) -> Dict[str, Any]:
        """生成文档"""
        logger.info(f"📝 Executing documentation skill")

        result = {
            "skill": self.config.name,
            "status": "completed",
            "docs_generated": []
        }

        # 这里可以实现实际的文档生成逻辑

        context.mark_executed(result)
        return result


class SkillManager:
    """Skill 管理器"""

    def __init__(self):
        self.skills: Dict[str, Skill] = {}
        self.skill_classes: Dict[str, type[Skill]] = {}

    def register_skill_class(
        self,
        skill_class: type[Skill],
        config: Optional[SkillConfig] = None
    ) -> None:
        """注册 Skill 类"""
        if config:
            skill_config = config
        else:
            # 从类获取配置
            skill_config = self._create_config_from_class(skill_class)

        name = skill_config.name

        if name in self.skill_classes:
            logger.warning(f"⚠️  Skill already registered: {name}")
            return

        self.skill_classes[name] = skill_class
        logger.info(f"✅ Registered skill class: {name}")

    def create_skill_instance(self, skill_name: str) -> Optional[Skill]:
        """创建 Skill 实例"""
        skill_class = self.skill_classes.get(skill_name)
        if not skill_class:
            logger.warning(f"⚠️  Skill not found: {skill_name}")
            return None

        try:
            skill = skill_class()
            self.skills[skill_name] = skill
            return skill
        except Exception as e:
            logger.error(f"❌ Failed to create skill instance: {e}")
            return None

    def get_skill(self, skill_name: str) -> Optional[Skill]:
        """获取 Skill 实例"""
        return self.skills.get(skill_name)

    def get_skill_class(self, skill_name: str) -> Optional[type[Skill]]:
        """获取 Skill 类"""
        return self.skill_classes.get(skill_name)

    def list_skills(self) -> List[Dict[str, Any]]:
        """列出所有已注册的 Skill"""
        return [
            {
                "name": name,
                "description": skill.config.description,
                "version": skill.config.version,
                "enabled": skill.enabled,
                "priority": skill.config.priority
            }
            for name, skill in self.skills.items()
        ]

    def list_skill_classes(self) -> List[str]:
        """列出所有已注册的 Skill 类名"""
        return list(self.skill_classes.keys())

    def get_triggered_skills(self, prompt: str) -> List[Skill]:
        """获取被触发的 Skills"""
        triggered = []

        for skill in self.skills.values():
            if skill.enabled and skill.is_triggered(prompt):
                triggered.append(skill)

        # 按优先级排序
        triggered.sort(key=lambda s: s.get_priority(), reverse=True)

        return triggered

    def enable_skill(self, skill_name: str) -> bool:
        """启用 Skill"""
        skill = self.get_skill(skill_name)
        if not skill:
            logger.warning(f"⚠️  Skill not found: {skill_name}")
            return False

        skill.enabled = True
        logger.info(f"✅ Enabled skill: {skill_name}")
        return True

    def disable_skill(self, skill_name: str) -> bool:
        """禁用 Skill"""
        skill = self.get_skill(skill_name)
        if not skill:
            logger.warning(f"⚠️  Skill not found: {skill_name}")
            return False

        skill.enabled = False
        logger.info(f"🚫 Disabled skill: {skill_name}")
        return True

    def _create_config_from_class(self, skill_class: type[Skill]) -> SkillConfig:
        """从类创建配置"""
        # 尝试从类获取配置
        if hasattr(skill_class, "__config__"):
            config_dict = getattr(skill_class, "__config__")
            return SkillConfig.from_dict(config_dict)

        # 使用默认配置
        return SkillConfig(name=skill_class.__name__.lower())

    def cleanup_all(self) -> None:
        """清理所有 Skills"""
        for skill in self.skills.values():
            try:
                skill.cleanup()
            except Exception as e:
                logger.warning(f"⚠️  Cleanup warning for {skill.get_name()}: {e}")

        self.skills.clear()
        logger.info("✅ All skills cleaned up")
