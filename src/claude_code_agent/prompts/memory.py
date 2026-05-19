"""Memory Prompts 实现"""
from typing import List, Dict, Any


class MemoryPrompts:
    """记忆提示词"""

    # Memory Context Prompt
    MEMORY_CONTEXT_PROMPT = """## Context from Previous Conversations

Use this information to maintain consistency and build upon previous discussions:

### What This Contains
- Relevant information from previous conversations
- Decisions made in earlier parts of the session
- Preferences and patterns established earlier
- Important details that might be relevant to current tasks

### How to Use It
1. **Check Before Making Decisions**: Refer back if you're making decisions
2. **Maintain Consistency**: Stay consistent with established patterns
3. **Build Progressively**: Use this to build upon previous work
4. **Reference When Appropriate**: Use relevant past information

### Important Notes
- This is context, not a direct history of conversation
- It focuses on relevant, useful information
- Use it to inform your decisions and actions"""

    # Memory Retrieval Prompt
    MEMORY_RETRIEVAL_PROMPT = """When considering what information to remember from this conversation, focus on:

1. **Decisions Made**: Important decisions about architecture, implementation, or design
2. **Established Patterns**: Preferences, standards, or conventions set during this session
3. **Technical Choices**: Technology selections, libraries, or frameworks chosen
4. **Custom Rules**: Any special rules or guidelines defined for this project
5. **User Preferences**: How the user prefers things to be done
6. **Critical Details**: Important details that might be relevant in future tasks"""

    def format_memories(self, memories: List[str]) -> str:
        """格式化记忆内容"""
        if not memories:
            return "No relevant memories from previous conversations."

        formatted = "## Relevant Context\n\n"
        for i, memory in enumerate(memories, 1):
            formatted += f"{i}. {memory}\n"

        return formatted

    def get_memory_context_prompt(self) -> str:
        """获取记忆上下文提示"""
        return self.MEMORY_CONTEXT_PROMPT

    def get_memory_retrieval_prompt(self) -> str:
        """获取记忆检索提示"""
        return self.MEMORY_RETRIEVAL_PROMPT

    def extract_relevant_info(
        self,
        conversation: List[Dict[str, str]],
        focus_areas: List[str]
    ) -> List[str]:
        """从对话中提取相关信息"""
        relevant_info = []

        for msg in conversation:
            content = msg.get("content", "").lower()
            for area in focus_areas:
                if area.lower() in content and len(content) > 20:
                    relevant_info.append(msg["content"][:200])

        return relevant_info[:5]  # Limit to top 5 relevant items
