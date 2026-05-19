"""Example usage of Claude Code Agent"""

import os
import asyncio
from pathlib import Path
from dotenv import load_dotenv

# 加载 .env 文件（如果存在）
for env_candidate in [
    Path(__file__).parent / ".env",       # 本文件所在目录
    Path.cwd() / ".env",                  # 当前工作目录
]:
    if env_candidate.exists():
        load_dotenv(env_candidate)
        break

from claude_code_agent import AgentRuntime, AgentConfig, ToolRegistry
from claude_code_agent.models.memory import MemoryType


async def example_basic_usage():
    """Basic agent execution example"""
    print("🚀 Basic Agent Example\n")

    # 从环境变量读取配置（优先），否则使用硬编码默认值
    provider = os.getenv("CLAUDE_PROVIDER", "deepseek")
    model = os.getenv("CLAUDE_MODEL", "deepseek-chat")
    api_key = os.getenv("CLAUDE_API_KEY")

    # Configure the agent
    config_kwargs = dict(
        model=model,
        provider=provider,
        max_iterations=5,
        verbose=True,
    )
    if api_key:
        config_kwargs["api_key"] = api_key

    config = AgentConfig(**config_kwargs)

    # Create the agent runtime
    runtime = AgentRuntime(config)

    # Execute with a prompt
    prompt = "Analyze what files would be needed to implement a simple todo list application"
    print(f"📝 Prompt: {prompt}\n")

    try:
        messages = await runtime.execute(prompt)

        print("\n✅ Agent completed!\n")
        print("--- Messages ---")
        for i, msg in enumerate(messages, 1):
            content = msg.content if isinstance(msg.content, str) else ""
            if content:
                print(f"\nMessage {i}:")
                print(content)

    except Exception as e:
        print(f"\n❌ Error: {e}")


async def example_with_tools():
    """Example using built-in tools"""
    print("🔧 Tools Example\n")

    # Create agent with specific tools
    config = AgentConfig(
        model="llama3:8b",
        provider="ollama",
        tool_names=["file_read", "file_write", "bash"],
        max_iterations=3
    )

    runtime = AgentRuntime(config)

    # Execute a task that would benefit from tools
    prompt = "Create a simple Python file with a function to calculate fibonacci numbers and add a brief comment explaining the algorithm"
    print(f"📝 Prompt: {prompt}\n")

    try:
        messages = await runtime.execute(prompt)

        print("\n✅ Task completed!\n")
        for msg in messages:
            content = msg.content if isinstance(msg.content, str) else ""
            if content:
                print(content)

    except Exception as e:
        print(f"\n❌ Error: {e}")


async def example_with_memory():
    """Example with memory-enabled agent"""
    print("💾 Memory Example\n")

    # 从环境变量读取配置
    api_key = os.getenv("CLAUDE_API_KEY")

    config_kwargs = dict(
        model="deepseek-chat",
        provider="deepseek",
        enable_memory=True,
        memory_type=MemoryType.USER_SCOPE,
        max_iterations=3
    )
    if api_key:
        config_kwargs["api_key"] = api_key

    config = AgentConfig(**config_kwargs)

    runtime = AgentRuntime(config)

    # Execute multiple prompts - memory will be used across them
    prompts = [
        "I'm building a Python web API",
        "The API should use FastAPI",
        "What libraries would you recommend?"
    ]

    for prompt in prompts:
        print(f"📝 Prompt: {prompt}\n")
        try:
            messages = await runtime.execute(prompt)
            print("---\n")
        except Exception as e:
            print(f"❌ Error: {e}\n")


async def example_inspect_tools():
    """Example inspecting available tools"""
    print("🔍 Tool Inspection Example\n")

    registry = ToolRegistry()
    tools = registry.list_tools()

    print(f"Available tools ({len(tools)}):\n")
    for tool_name in tools[:10]:  # Show first 10
        tool = registry.get(tool_name)
        if tool:
            print(f"  • {tool.name}: {tool.description}")

    if len(tools) > 10:
        print(f"  ... and {len(tools) - 10} more")


async def main():
    """Run all examples"""
    print("=" * 60)
    print("Claude Code Agent - Examples")
    print("=" * 60)
    print()

    # Run examples (in order)
    await example_inspect_tools()
    print("\n" + "=" * 60 + "\n")

    await example_basic_usage()
    print("\n" + "=" * 60 + "\n")

    await example_with_tools()
    print("\n" + "=" * 60 + "\n")

    await example_with_memory()
    print("\n" + "=" * 60 + "\n")


if __name__ == "__main__":
    # Run the examples
    asyncio.run(main())
