"""内置工具包"""
from .bash_tool import BashTool, BashToolWithBlacklist
from .file_tool import FileReadTool, FileWriteTool, FileEditTool, GlobTool
from .web_fetch import WebFetchTool
from .mcp_tool import MCPTool
from .lsp_tool import LSPTool
from .remote_trigger import RemoteTriggerTool
from ..registry import ToolRegistry

__all__ = [
    "BashTool",
    "FileReadTool",
    "FileWriteTool",
    "FileEditTool",
    "GlobTool",
    "WebFetchTool",
    "MCPTool",
    "LSPTool",
    "RemoteTriggerTool",
]


# 自动注册所有内置工具
def _register_built_in_tools() -> None:
    """在模块加载时注册所有内置工具"""
    ToolRegistry.register("bash", BashTool, priority=10)
    ToolRegistry.register("bash_with_blacklist", BashToolWithBlacklist, priority=9)
    ToolRegistry.register("file_read", FileReadTool, priority=8)
    ToolRegistry.register("file_write", FileWriteTool, priority=7)
    ToolRegistry.register("file_edit", FileEditTool, priority=6)
    ToolRegistry.register("glob", GlobTool, priority=5)
    ToolRegistry.register("web_fetch", WebFetchTool, priority=4)
    ToolRegistry.register("mcp", MCPTool, priority=3)
    ToolRegistry.register("lsp", LSPTool, priority=2)
    ToolRegistry.register("remote_trigger", RemoteTriggerTool, priority=1)

    # 列出已注册的工具
    registered = ToolRegistry.list_tools()
    from loguru import logger
    logger.info(f"🔧 Registered {len(registered)} built-in tools: {', '.join(registered)}")


# 在模块加载时自动注册工具
_register_built_in_tools()
