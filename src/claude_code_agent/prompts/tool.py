"""Tool Prompts 实现"""
from typing import List, Dict, Any


class ToolPrompts:
    """工具提示词"""

    # 工具使用指南
    TOOL_USAGE_GUIDE = """## Tool Usage Guide

### When to Use Each Tool

**file_read**
- Read code files to understand context
- Check file contents before making edits
- Verify changes after editing
- Investigate errors or issues

**file_write**
- Create new files
- Write content when you're certain of what you're doing
- Always read the file first if it exists

**file_edit**
- Make precise edits to existing files
- Use text-based edits when you know the exact text to replace
- Use line-range edits when you want to replace specific sections
- NEVER use brute-force text replacement

**bash**
- Execute shell commands or scripts
- Install packages when needed
- Run tests or verification commands
- Access system information when necessary
- Use caution with destructive commands

**web_fetch**
- Get information from the web
- Check documentation or resources
- Fetch content when you need external information

**mcp**
- Interact with Model Context Protocol servers
- Use when you need specialized server functionality

**lsp**
- Interact with Language Server Protocol servers
- Get code intelligence features

**remote_trigger**
- Trigger remote operations
- Send events to webhooks or APIs
- Execute remote functions"""

    # Tool Suggestion Prompt
    TOOL_SUGGESTION_PROMPT = """Based on the conversation and task, determine which tools would be most helpful:

1. **file_read**: Use when you need to understand code, files, or data
2. **file_write**: Use when you need to create new files or write new content
3. **file_edit**: Use when you need to make specific edits to existing files
4. **bash**: Use when you need to run commands, scripts, or access the terminal
5. **web_fetch**: Use when you need external information from the web
6. **mcp**: Use when you need to interact with MCP servers
7. **lsp**: Use when you need code intelligence features
8. **remote_trigger**: Use when you need to trigger remote operations

For each tool you suggest, provide:
- The tool name
- Why it's needed for this task
- What specific operation you'll perform with it"""

    # Edit Best Practices
    EDIT_BEST_PRACTICES = """## File Edit Best Practices

1. **Read First**: Always use file_read to understand the current state before editing
2. **Be Specific**: Use precise text or line ranges for edits
3. **Explain Changes**: Always explain WHY you're making each change
4. **Verify Edits**: After editing, verify the changes work correctly
5. **Test**: Suggest how to test the changes

### Edit Examples

**Good Edit**:
```
1. Read the file to understand the structure
2. Edit the specific function that needs modification
3. Explain why this change is needed
4. Suggest verification steps
```

**Bad Edit**:
```
1. Edit the entire file without reading it first
2. Use vague text replacements
3. Don't explain the reasoning
4. Skip verification
```"""

    def get_tool_usage_guide(self) -> str:
        """获取工具使用指南"""
        return self.TOOL_USAGE_GUIDE

    def get_tool_suggestion_prompt(self) -> str:
        """获取工具建议提示"""
        return self.TOOL_SUGGESTION_PROMPT

    def get_edit_best_practices(self) -> str:
        """获取编辑最佳实践"""
        return self.EDIT_BEST_PRACTICES

    def suggest_tools_for_task(
        self,
        task_description: str,
        context: Dict[str, Any]
    ) -> List[str]:
        """根据任务描述建议工具"""
        suggested_tools = []

        # 分析任务描述，建议合适的工具
        task_lower = task_description.lower()

        if any(word in task_lower for word in ["read", "analyze", "check", "understand"]):
            suggested_tools.append("file_read")

        if any(word in task_lower for word in ["edit", "modify", "change", "update", "add", "remove"]):
            suggested_tools.append("file_edit")

        if any(word in task_lower for word in ["create", "write", "generate"]):
            suggested_tools.append("file_write")

        if any(word in task_lower for word in ["run", "execute", "test", "install"]):
            suggested_tools.append("bash")

        if any(word in task_lower for word in ["web", "internet", "fetch", "get"]):
            suggested_tools.append("web_fetch")

        return list(set(suggested_tools))  # Remove duplicates
