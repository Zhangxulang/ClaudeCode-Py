# Claude Code Agent

AI-powered code analysis and editing agent built with Python.

## Features

- **Code Analysis**: Analyze code, find issues, and explain functionality
- **Code Editing**: Make changes to code with precision and care
- **Code Review**: Review code for quality, security, and best practices
- **Memory System**: Context-aware memory for continuous conversation
- **Tool System**: Extensible tool ecosystem for file operations, shell commands, and more
- **Multiple LLM Providers**: Support for Anthropic, OpenAI, Ollama, Gemini, and OpenRouter
- **CLI & API**: Command-line interface and WebSocket API for integration
- **Memory Management**: Automatic memory extraction, retrieval, and compression

## Installation

```bash
pip install -e .
```

## Quick Start

### Command Line

```bash
# Run with a prompt
claude-code-agent run "Analyze this code for potential issues"

# Create a new session
claude-code-agent new_session

# List sessions
claude-code-agent list_sessions

# Show memory
claude-code-agent show_memory
```

### Python API

```python
from claude_code_agent import AgentRuntime, AgentConfig

# Configure the agent
config = AgentConfig(
    model="claude-sonnet-4-5-20251001",
    provider="anthropic"
)

# Create and run the agent
runtime = AgentRuntime(config)
messages = await runtime.execute("Analyze this code for potential issues")

for msg in messages:
    print(msg.content)
```

## Architecture

### Modules

- **agent/** - Agent runtime, execution loop, planner, and reflection systems
- **tools/** - Tool system with registry, dispatcher, and built-in tools
- **models/** - Type definitions for messages, tools, and events
- **providers/** - LLM provider implementations (Anthropic, OpenAI, Ollama, etc.)
- **prompts/** - Prompt building and system prompts
- **memory/** - Memory management, extraction, and retrieval
- **services/** - Session management and memory extraction services
- **cli/** - Command-line interface
- **config/** - Configuration management
- **core/** - Core components like state and bootstrap
- **extensions/** - Skills and remote triggers
- **utils/** - Utility functions for async operations, streaming, caching, and logging

### Design Patterns

- **ReAct Agent Pattern**: Reasoning + Acting loop
- **Dependency Injection**: Manual DI implementation
- **Factory Pattern**: ToolRegistry for tool management
- **Adapter Pattern**: LLM provider abstractions
- **Middleware Pattern**: Pre/post execute hooks
- **Strategy Pattern**: Multiple LLM provider support

## Configuration

Create a configuration file at `.claude/settings.json`:

```json
{
  "config_type": "base",
  "agent": {
    "name": "Claude Code Agent",
    "provider": "anthropic",
    "model": "claude-sonnet-4-5-20251001",
    "max_iterations": 10,
    "timeout": 120,
    "enable_memory": true
  },
  "memory": {
    "memory_type": "user",
    "max_memories": 100
  }
}
```

## Built-in Tools

- `file_read`: Read file contents
- `file_write`: Write content to files
- `file_edit`: Edit existing files
- `bash`: Execute shell commands
- `web_fetch`: Fetch web content
- `mcp`: Model Context Protocol integration
- `lsp`: Language Server Protocol integration
- `remote_trigger`: Trigger remote operations

## Memory System

The memory system automatically extracts and stores relevant information from conversations:

- **Decision记忆**: Important decisions made during conversation
- **Preference记忆**: User preferences and choices
- **Context记忆**: Project context and setup information
- **Best Practice记忆**: Established patterns and conventions

## LLM Providers

- **Anthropic**: Claude models (claude-sonnet, claude-opus, claude-haiku)
- **OpenAI**: GPT-4, GPT-3.5 models
- **Ollama**: Local LLM deployment
- **Gemini**: Google Gemini models
- **DeepSeeek**: deepseek-v4-pro
- **ZhipuAI**: glm-4.7-flash
- **OpenRouter**: Multi-provider model access

## Development

```bash
# Install dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Run linter
ruff check .
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

## License

MIT License

## Author

Claude Code Agent
