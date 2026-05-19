"""Context Prompts 实现"""
from typing import Dict, Any, List


class ContextPrompts:
    """上下文提示词"""

    # Conversation Context
    CONVERSATION_CONTEXT = """## Conversation Context

Use this information to maintain continuity and build upon previous responses:

### Your Previous Responses
These were your previous responses to the user. Consider how to build upon them:

"""

    # Task Context
    TASK_CONTEXT = """## Task Context

### What You're Working On
Understanding the broader context of your work helps you:

1. Make more informed decisions
2. Maintain consistency across multiple changes
3. Identify related issues that might need attention
4. Provide more comprehensive solutions

### Current Focus
This is what you're currently working on. Keep this in mind when:
- Making new decisions
- Suggesting changes
- Answering questions
- Providing solutions"""

    # Tool Execution Context
    TOOL_EXECUTION_CONTEXT = """## Tool Execution Context

Recent tool executions have been performed. Consider the results when:

1. Making subsequent decisions
2. Planning next steps
3. Debugging issues
4. Explaining changes

### Recent Tool Results
- Tool: file_read
- Result: Successfully read [filename]
- Context: Understanding current file structure

- Tool: bash
- Result: Command executed successfully
- Context: Package installed/verified

Use these results to inform your decisions and actions."""

    def get_conversation_context(self, responses: list) -> str:
        """获取对话上下文"""
        if not responses:
            return self.CONVERSATION_CONTEXT

        context = self.CONVERSATION_CONTEXT
        for i, response in enumerate(responses[-5:], 1):  # Last 5 responses
            context += f"{i}. {response[:200]}...\n\n"

        return context

    def get_task_context(self, task_info: Dict[str, Any]) -> str:
        """获取任务上下文"""
        if not task_info:
            return self.TASK_CONTEXT

        context = self.TASK_CONTEXT
        context += f"### Current Task\n{task_info.get('task', '')}\n\n"

        if task_info.get("steps"):
            context += "### Planned Steps\n"
            for step in task_info["steps"]:
                context += f"- {step}\n"

        return context

    def get_tool_execution_context(
        self,
        tool_results: List[Dict[str, Any]]
    ) -> str:
        """获取工具执行上下文"""
        if not tool_results:
            return self.TOOL_EXECUTION_CONTEXT

        context = self.TOOL_EXECUTION_CONTEXT
        context += "### Recent Tool Results\n\n"

        for result in tool_results[-3:]:  # Last 3 results
            context += f"Tool: {result.get('tool', 'Unknown')}\n"
            context += f"Status: {result.get('status', 'Unknown')}\n"
            context += f"Output: {result.get('output', '')[:150]}...\n\n"

        return context

    def build_context_summary(
        self,
        task: str,
        conversation_history: list,
        tool_results: list
    ) -> str:
        """构建上下文摘要"""
        summary = ["# Context Summary\n\n"]

        summary.append("## Current Task")
        summary.append(f"{task}\n\n")

        summary.append("## Recent Conversation")
        summary.append(self.get_conversation_context(conversation_history))

        summary.append("## Recent Tool Results")
        summary.append(self.get_tool_execution_context(tool_results))

        return "\n".join(summary)
