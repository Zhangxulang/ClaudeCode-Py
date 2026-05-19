"""Claude Code Agent - AI-powered Code Analysis and Editing Agent"""
__version__ = "1.0.0"
__author__ = "Claude Code Agent"

from .agent.runtime import AgentRuntime, AgentConfig, AgentContext
from .tools import (
    BaseTool,
    Tool,
    ToolExecutionContext,
    ToolResult,
    ToolRegistry,
    ToolDispatcher,
    ToolExecutor
)
from . import providers
from .models import (
    Message,
    UserMessage,
    AssistantMessage,
    SystemMessage,
    ContentType,
    ContentBlock,
    TextContent,
    ToolUseBlock,
    ToolResultBlock,
    Tool,
    ToolResult,
    ToolExecutionContext,
    ToolCall,
    ToolProgress,
    ToolExecutionStatus,
    ValidationResult,
    MemoryType,
    Memory,
    MemorySummary,
    MemoryRetrievalResult,
    StreamEvent,
    EventType,
    LogEntry,
    LogLevel,
    Session,
    Transcript,
    TranscriptMessage
)

__all__ = [
    # Version
    "__version__",
    "__author__",

    # Agent
    "AgentRuntime",
    "AgentConfig",
    "AgentContext",

    # Tools
    "BaseTool",
    "Tool",
    "ToolExecutionContext",
    "ToolResult",
    "ToolRegistry",
    "ToolDispatcher",
    "ToolExecutor",

    # Models
    "Message",
    "UserMessage",
    "AssistantMessage",
    "SystemMessage",
    "ContentType",
    "ContentBlock",
    "TextContent",
    "ToolUseBlock",
    "ToolResultBlock",
    "Tool",
    "ToolResult",
    "ToolExecutionContext",
    "ToolCall",
    "ToolProgress",
    "ToolExecutionStatus",
    "ValidationResult",
    "MemoryType",
    "Memory",
    "MemorySummary",
    "MemoryRetrievalResult",
    "StreamEvent",
    "EventType",
    "LogEntry",
    "LogLevel",
    "Session",
    "Transcript",
    "TranscriptMessage",
]
