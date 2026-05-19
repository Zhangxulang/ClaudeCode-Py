"""CLI Arguments Parser"""
import sys
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from loguru import logger

import typer
from typer import Context


@dataclass
class CLIArgsParser:
    """CLI 参数解析器"""

    # 命令行参数
    prompt: Optional[str] = None
    session: Optional[str] = None
    model: str = "claude-sonnet-4-5-20251001"
    provider: str = "anthropic"
    max_iterations: int = 10
    timeout: int = 120
    interactive: bool = False
    output: Optional[str] = None
    verbose: bool = False
    debug: bool = False

    # 子命令参数
    new_session: bool = False
    list_sessions: bool = False
    show_memory: bool = False
    config: bool = False
    show_config: bool = False
    config_path: Optional[str] = None
    version: bool = False

    def parse_args(self) -> Dict[str, Any]:
        """解析命令行参数"""
        args = {}

        # 检查是否是子命令
        if len(sys.argv) >= 2:
            command = sys.argv[1]

            # Run 命令
            if command == "run":
                args.update({
                    "prompt": self.prompt,
                    "session": self.session,
                    "model": self.model,
                    "provider": self.provider,
                    "max_iterations": self.max_iterations,
                    "timeout": self.timeout,
                    "interactive": self.interactive,
                    "output": self.output,
                    "verbose": self.verbose
                })

            # New session 命令
            elif command == "new_session":
                args.update({
                    "session_id": self.session,
                    "verbose": self.verbose
                })

            # List sessions 命令
            elif command == "list_sessions":
                args.update({
                    "verbose": self.verbose
                })

            # Show memory 命令
            elif command == "show_memory":
                args.update({
                    "session_id": self.session,
                    "verbose": self.verbose
                })

            # Config 命令
            elif command == "config":
                args.update({
                    "show": self.show_config,
                    "path": self.config_path
                })

            # Version 命令
            elif command == "version":
                args.update({
                    "version": self.version
                })

        return args

    def validate_args(self) -> bool:
        """验证参数"""
        errors = []

        # 验证必填参数
        if self.new_session and self.session:
            errors.append(f"Cannot specify both --session and new_session command")

        if self.show_memory and self.session:
            errors.append(f"Cannot specify both --session and show_memory command")

        # 验证运行时参数
        if self.timeout <= 0:
            errors.append("Timeout must be positive")

        if self.max_iterations <= 0:
            errors.append("Max iterations must be positive")

        if errors:
            for error in errors:
                logger.error(f"❌ {error}")
            return False

        return True

    @classmethod
    def from_typer_context(cls, ctx: Context) -> "CLIArgsParser":
        """从 Typer Context 创建解析器"""
        return cls(
            prompt=ctx.params.get("prompt"),
            session=ctx.params.get("session"),
            model=ctx.params.get("model", "claude-sonnet-4-5-20251001"),
            provider=ctx.params.get("provider", "anthropic"),
            max_iterations=ctx.params.get("max_iterations", 10),
            timeout=ctx.params.get("timeout", 120),
            interactive=ctx.params.get("interactive", False),
            output=ctx.params.get("output"),
            verbose=ctx.params.get("verbose", False),
            debug=ctx.params.get("debug", False)
        )


@dataclass
class CommandHelp:
    """命令帮助信息"""

    command: str
    description: str
    usage: str
    options: Dict[str, str] = field(default_factory=dict)

    def print_help(self) -> None:
        """打印帮助信息"""
        help_text = f"""{self.command} - {self.description}

Usage:
    {self.usage}

Options:
"""

        for option, description in self.options.items():
            help_text += f"    {option}\n        {description}\n"

        print(help_text)


def print_help_text(command: str = "run") -> None:
    """打印帮助文本"""
    help_info: Dict[str, CommandHelp] = {
        "run": CommandHelp(
            command="run",
            description="Run the agent with a prompt",
            usage="claude-code-agent run [PROMPT] [OPTIONS]",
            options={
                "--prompt TEXT": "The prompt for the agent",
                "--session ID": "Session ID to use",
                "--model TEXT": "Model to use (default: claude-sonnet-4-5-20251001)",
                "--provider TEXT": "LLM provider (default: anthropic)",
                "--max-iterations INT": "Maximum iterations (default: 10)",
                "--timeout INT": "Timeout in seconds (default: 120)",
                "--interactive": "Interactive mode",
                "--output FILE": "Output file path",
                "--verbose / --no-verbose": "Enable verbose output",
                "--debug / --no-debug": "Enable debug mode"
            }
        ),
        "new_session": CommandHelp(
            command="new_session",
            description="Create a new session",
            usage="claude-code-agent new_session [OPTIONS]",
            options={
                "--session ID": "Custom session ID",
                "--verbose / --no-verbose": "Enable verbose output"
            }
        ),
        "list_sessions": CommandHelp(
            command="list_sessions",
            description="List all sessions",
            usage="claude-code-agent list_sessions [OPTIONS]",
            options={
                "--verbose / --no-verbose": "Enable verbose output"
            }
        ),
        "show_memory": CommandHelp(
            command="show_memory",
            description="Show memory for a session",
            usage="claude-code-agent show_memory [OPTIONS]",
            options={
                "--session ID": "Session ID to show memory for",
                "--verbose / --no-verbose": "Enable verbose output"
            }
        ),
        "config": CommandHelp(
            command="config",
            description="Manage configuration",
            usage="claude-code-agent config [OPTIONS]",
            options={
                "--show": "Show current configuration",
                "--path PATH": "Path to config file"
            }
        ),
        "version": CommandHelp(
            command="version",
            description="Show version information",
            usage="claude-code-agent version"
        )
    }

    if command in help_info:
        help_info[command].print_help()
    else:
        print("Available commands:")
        for cmd in help_info.keys():
            print(f"  {cmd}")
