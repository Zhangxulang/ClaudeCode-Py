"""CLI 主程序"""
import asyncio
import sys
import os
from pathlib import Path
from typing import Optional
from loguru import logger

import typer
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

from ..agent.runtime import AgentRuntime, AgentConfig
from ..services.SessionMemory import SessionMemoryManager
from ..services.extractMemories import MemoryExtractor
from ..config.settings import load_settings, Settings
from ..config.types import LLMProviderConfig

# 加载 .env 文件 - 从项目根目录或当前工作目录查找
for env_candidate in [
    Path(__file__).parent.parent.parent.parent / ".env",  # 项目根目录
    Path.cwd() / ".env",  # 当前工作目录
]:
    if env_candidate.exists():
        from dotenv import load_dotenv
        load_dotenv(env_candidate)
        logger.info(f"✅ Loaded .env from: {env_candidate}")
        break

# 初始化 Rich Console
console = Console()


app = typer.Typer(
    name="claude-code-agent",
    help="AI-powered code analysis and editing agent",
    context_settings={"help_option_names": ["-h", "--help"]}
)


# 全局设置
settings: Optional[Settings] = None


@app.callback()
def callback(
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Enable verbose output"),
    debug: bool = typer.Option(False, "--debug", "-d", help="Enable debug mode")
) -> None:
    """Claude Code Agent - AI-powered code analysis and editing"""
    global settings

    # 配置日志
    logger.remove()
    logger.add(
        sys.stderr,
        level="DEBUG" if debug else ("INFO" if verbose else "WARNING"),
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <level>{message}</level>"
    )

    # 加载设置
    try:
        settings = load_settings()
    except Exception as e:
        logger.warning(f"⚠️  Could not load settings: {e}")
        settings = None

    if verbose or debug:
        logger.info(f"Settings loaded from: {settings.config_file if settings else 'not found'}")


@app.command()
def run(
    prompt: str = typer.Argument(..., help="Prompt for the agent"),
    model: str = typer.Option("claude-sonnet-4-5-20251001", help="Model to use"),
    provider: str = typer.Option("anthropic", help="LLM provider"),
    session: Optional[str] = typer.Option(None, help="Session ID"),
    max_iterations: int = typer.Option(10, help="Maximum iterations"),
    timeout: int = typer.Option(120, help="Timeout in seconds"),
    interactive: bool = typer.Option(False, "--interactive", "-i", help="Interactive mode"),
    output: Optional[str] = typer.Option(None, help="Output file path"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Verbose output"),
) -> None:
    """Run the agent with a prompt"""
    logger.info(f"🚀 Starting agent execution")

    # 从环境变量读取配置（优先级: 命令行显式参数 > 环境变量 > 代码默认值）
    env_provider = os.getenv("CLAUDE_PROVIDER")
    env_model = os.getenv("CLAUDE_MODEL")

    # 确定最终使用的 provider 和 model
    # 如果用户传了非默认值，说明是显式指定 -> 用命令行值
    # 否则回退到环境变量，环境变量也没有则用代码默认值
    actual_provider = (provider if provider != "anthropic" else (env_provider or "anthropic")).lower()
    actual_model = model if model != "claude-sonnet-4-5-20251001" else (env_model or "claude-sonnet-4-5-20251001")

    # 根据 actual_provider 动态选择 API key 环境变量
    # 先尝试 provider 专用 env var，再回退到 CLAUDE_API_KEY
    provider_api_key_vars = {
        "anthropic": ["ANTHROPIC_API_KEY"],
        "openai":    ["OPENAI_API_KEY"],
        "deepseek":  ["DEEPSEEK_API_KEY"],
        "zhipu":     ["ZHIPU_API_KEY"],
    }
    api_key_vars = provider_api_key_vars.get(actual_provider, [])
    env_api_key = None
    for var in api_key_vars:
        val = os.getenv(var)
        if val:
            env_api_key = val
            break
    if not env_api_key:
        env_api_key = os.getenv("CLAUDE_API_KEY")

    # 创建 Agent 配置
    provider_config = {
        "model": actual_model,
        "provider_name": actual_provider,
        "max_tokens": 8192,
        "temperature": 0.7,
        "top_p": 1.0,
        "timeout": 60,
    }

    # 传递 API key（所有需要 key 的 provider 都支持）
    if actual_provider in ["anthropic", "openai", "deepseek", "zhipu"]:
        provider_config["api_key"] = env_api_key

    # Provider 特定的 base_url
    if actual_provider == "ollama":
        provider_config["base_url"] = "http://127.0.0.1:11434"
    elif actual_provider == "deepseek":
        provider_config["base_url"] = "https://api.deepseek.com/v1"

    agent_config = AgentConfig(
        provider_config=provider_config,
        max_iterations=max_iterations,
        timeout=timeout,
        verbose=verbose,
        stream=True
    )

    # 创建运行时
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
        transient=not verbose
    ) as progress:
        task = progress.add_task("Initializing agent...", total=100)

        runtime = AgentRuntime(agent_config)

        progress.update(task, advance=20)

        # 执行 Agent
        if interactive:
            # 交互式模式
            console.print(Panel("Interactive mode (not yet implemented)", title="Mode"))
            return

        try:
            progress.update(task, advance=20, description="Executing agent...")
            messages = asyncio.run(runtime.execute(prompt))

            progress.update(task, advance=40, description="Processing results...")

            # 显示结果
            for msg in messages:
                content = msg.content if isinstance(msg.content, str) else ""
                if content:
                    console.print(f"\n{content}")

            progress.update(task, advance=20, description="Done!")

            # 保存到输出文件
            if output:
                with open(output, 'w', encoding='utf-8') as f:
                    f.write(str(messages))

                console.print(f"\n✅ Results saved to: {output}")

        except Exception as e:
            logger.error(f"❌ Agent execution failed: {e}")
            console.print(f"\n❌ Error: {e}", style="bold red")
            raise typer.Exit(code=1)


@app.command()
def new_session(
    session_id: Optional[str] = typer.Option(None, help="Session ID"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Verbose output")
) -> None:
    """Create a new session"""
    manager = SessionMemoryManager()
    session = manager.create_session(session_id)

    console.print(f"✅ New session created: {session.session_id}")
    console.print(f"   Duration: {session.get_duration_seconds():.2f}s")
    console.print(f"   Messages: {session.get_message_count()}")
    console.print(f"   Tool calls: {session.get_tool_call_count()}")


@app.command()
def list_sessions(
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Verbose output")
) -> None:
    """List all sessions"""
    manager = SessionMemoryManager()
    sessions = manager.get_all_sessions()

    if not sessions:
        console.print("No sessions found.")
        return

    table = Table(title="Sessions")
    table.add_column("Session ID", style="cyan")
    table.add_column("Duration", style="green")
    table.add_column("Messages", style="blue")
    table.add_column("Tool Calls", style="magenta")

    for session_id in sessions:
        stats = manager.get_session_stats(session_id)
        session = manager.get_session(session_id)

        table.add_row(
            session_id,
            f"{stats.get('duration_seconds', 0):.2f}s",
            str(stats.get('message_count', 0)),
            str(stats.get('tool_call_count', 0))
        )

    console.print(table)


@app.command()
def show_memory(
    session_id: Optional[str] = typer.Option(None, help="Session ID to show memory for"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Verbose output")
) -> None:
    """Show memory for a session"""
    manager = SessionMemoryManager()

    if session_id:
        session = manager.get_session(session_id)
        if not session:
            console.print(f"❌ Session not found: {session_id}", style="bold red")
            raise typer.Exit(code=1)

        memories = session.export_as_memory()
        console.print(f"Memory for session {session_id}: {len(memories)} items")

        for i, memory in enumerate(memories, 1):
            console.print(f"  {i}. [{memory.type.value}] {memory.content[:100]}...")

    else:
        # Show global memory
        summary = manager.get_global_memory_summary()
        console.print(f"Global memory: {summary['total_memories']} total memories")

        # Show by type
        for mem_type, count in summary['memories_by_type'].items():
            console.print(f"  - {mem_type}: {count}")


@app.command()
def config(
    show: bool = typer.Option(False, "--show", help="Show current configuration"),
    path: Optional[str] = typer.Option(None, help="Path to config file")
) -> None:
    """Manage configuration"""
    global settings

    try:
        if show:
            if settings:
                console.print(Panel(str(settings), title="Current Configuration"))
            else:
                console.print("No configuration loaded.")
        elif path:
            # Show config file
            console.print(f"Configuration file: {path}")

    except Exception as e:
        console.print(f"❌ Error: {e}", style="bold red")
        raise typer.Exit(code=1)


@app.command()
def version() -> None:
    """Show version information"""
    from .. import __version__

    console.print(f"Claude Code Agent v{__version__}")


def main() -> None:
    """Entry point for the CLI"""
    app()


if __name__ == "__main__":
    main()
