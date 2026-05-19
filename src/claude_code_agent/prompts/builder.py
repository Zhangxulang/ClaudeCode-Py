"""Prompt Builder 实现"""
from typing import Any, Dict, List, Optional, List as TypedList
from dataclasses import dataclass, field
from loguru import logger

from ..models.message import Message, SystemMessage, UserMessage, AssistantMessage
from .system import SystemPrompts
from .tool import ToolPrompts
from .memory import MemoryPrompts


@dataclass
class PromptContext:
    """Prompt 上下文"""
    # 上下文信息
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    task_description: Optional[str] = None
    current_step: int = 0
    max_steps: int = 10

    # 用户信息
    user_name: Optional[str] = None
    user_role: Optional[str] = None

    # 上下文数据
    context_data: Dict[str, Any] = field(default_factory=dict)

    # 限制
    max_message_length: int = 10000
    max_memory_length: int = 20

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "user_id": self.user_id,
            "session_id": self.session_id,
            "task_description": self.task_description,
            "current_step": self.current_step,
            "max_steps": self.max_steps,
            "user_name": self.user_name,
            "user_role": self.user_role,
            "context_data": self.context_data
        }


class PromptBuilder:
    """Prompt Builder"""

    def __init__(self):
        self.system_prompts = SystemPrompts()
        self.tool_prompts = ToolPrompts()
        self.memory_prompts = MemoryPrompts()

    def build_system_prompt(
        self,
        config: PromptContext
    ) -> SystemMessage:
        """构建系统提示词"""
        # 获取基础系统提示
        base_prompt = self.system_prompts.get_base_prompt()

        # 根据上下文添加额外信息
        extras = []

        if config.user_name:
            extras.append(f"User Name: {config.user_name}")

        if config.user_role:
            extras.append(f"User Role: {config.user_role}")

        if config.task_description:
            extras.append(f"Task: {config.task_description}")

        extras.append(f"Current Step: {config.current_step}/{config.max_steps}")

        # 组合系统提示
        system_text = base_prompt
        if extras:
            system_text += "\n\n## Context\n" + "\n".join(extras)

        return SystemMessage(content=system_text)

    def build_user_prompt(
        self,
        messages: List[Message],
        context: PromptContext
    ) -> UserMessage:
        """构建用户提示词"""
        # 获取最近的 N 条消息
        recent_messages = messages[-10:] if messages else []

        # 获取相关记忆
        memories = self._get_relevant_memories(messages, context)

        # 构建用户提示
        prompt_parts = []

        # 添加记忆
        if memories:
            memory_text = self.memory_prompts.format_memories(memories)
            prompt_parts.append(f"## Relevant Memory\n{memory_text}\n")

        # 添加最近的对话历史
        if recent_messages:
            history_text = self._format_message_history(recent_messages)
            prompt_parts.append(f"## Recent Conversation\n{history_text}\n")

        # 构建最终用户提示
        user_prompt = "\n".join(prompt_parts)

        # 截断过长提示
        if len(user_prompt) > context.max_message_length:
            user_prompt = self._truncate_prompt(user_prompt, context.max_message_length)

        return UserMessage(content=user_prompt)

    def build_tool_suggestion_prompt(
        self,
        available_tools: List[Dict[str, Any]],
        context: PromptContext
    ) -> str:
        """构建工具建议提示"""
        if not available_tools:
            return ""

        prompt_parts = ["### Available Tools\n"]

        for tool in available_tools:
            prompt_parts.append(
                f"- **{tool['name']}**: {tool.get('description', 'No description')}"
            )

        return "\n".join(prompt_parts) + "\n"

    def build_reflection_prompt(
        self,
        reflection: Dict[str, Any]
    ) -> str:
        """构建反思提示"""
        prompt_parts = ["### Reflection Analysis\n"]

        if reflection.get("summary"):
            prompt_parts.append(f"- Summary: {reflection['summary']}")

        if reflection.get("strengths"):
            prompt_parts.append("\n- Strengths:")
            for strength in reflection["strengths"]:
                prompt_parts.append(f"  - {strength}")

        if reflection.get("areas_for_improvement"):
            prompt_parts.append("\n- Areas for Improvement:")
            for area in reflection["areas_for_improvement"]:
                prompt_parts.append(f"  - {area}")

        return "\n".join(prompt_parts) + "\n"

    def _get_relevant_memories(
        self,
        messages: List[Message],
        context: PromptContext
    ) -> List[str]:
        """获取相关记忆"""
        # 这里可以实现更复杂的记忆检索逻辑
        # 简化版本：从消息中提取关键词
        relevant_memories = []

        for msg in messages:
            if isinstance(msg.content, str) and len(msg.content) > 100:
                words = msg.content.lower().split()
                relevant_memories.extend(words[:10])

        return relevant_memories[:context.max_memory_length]

    def _format_message_history(
        self,
        messages: List[Message]
    ) -> str:
        """格式化消息历史"""
        history_parts = []

        for msg in messages:
            role = msg.role.upper()
            content = msg.content if isinstance(msg.content, str) else ""

            # 截断长内容
            if len(content) > 500:
                content = content[:500] + "..."

            history_parts.append(f"{role}: {content}")

        return "\n".join(history_parts)

    def _truncate_prompt(
        self,
        prompt: str,
        max_length: int
    ) -> str:
        """截断提示"""
        if len(prompt) <= max_length:
            return prompt

        # 保留开头和结尾
        prefix = "Context has been truncated due to length. "

        if max_length < 100:
            return prefix + prompt[:max_length]

        keep = max_length - len(prefix) - 100
        return (
            prefix +
            prompt[:keep] +
            "\n... (rest truncated)\n" +
            prompt[-100:]
        )
