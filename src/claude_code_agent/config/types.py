"""Config Types"""
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field, field_validator, model_validator, ConfigDict


class ConfigType(str):
    """配置类型"""
    BASE = "base"
    DEVELOPMENT = "development"
    PRODUCTION = "production"
    TEST = "test"

    model_config = ConfigDict(arbitrary_types_allowed=True)


class LLMProviderConfig(BaseModel):
    """LLM Provider 配置"""
    provider: str
    model: str
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    max_tokens: int = Field(default=8192, ge=1, le=128000)
    temperature: float = Field(default=0.7, ge=-1, le=2)
    top_p: float = Field(default=1.0, ge=0, le=1)
    timeout: int = Field(default=60, ge=1)
    enable_streaming: bool = True
    enable_cache: bool = True
    system_prompt: Optional[str] = None

    model_config = ConfigDict(extra="ignore")


class AgentConfig(BaseModel):
    """Agent 配置"""
    name: str = "Claude Code Agent"
    description: str = "AI-powered code analysis and editing agent"

    # LLM 配置
    provider_config: LLMProviderConfig = Field(default_factory=LLMProviderConfig)

    model_config = ConfigDict(arbitrary_types_allowed=True)

    # 运行时配置
    max_iterations: int = Field(default=10, ge=1, le=50)
    timeout: int = Field(default=120, ge=10, le=600)
    verbose: bool = False
    stream: bool = True

    # 工具配置
    enable_tools: bool = True
    tool_names: List[str] = Field(default_factory=list)

    # 记忆配置
    enable_memory: bool = True
    memory_type: str = "user"
    memory_summary_limit: int = Field(default=20, ge=1, le=100)

    # 反馈配置
    enable_feedback: bool = True

    # 其他配置
    debug: bool = False

    @model_validator(mode='before')
    @classmethod
    def validate_provider_config(cls, v: Any) -> Any:
        """验证并处理 provider_config - 在 Pydantic 验证之前运行"""
        if isinstance(v, dict):
            # 如果 dict 缺少 provider_config 字段，尝试从顶层获取
            if 'provider_config' not in v:
                # provider_config 可能在顶层
                if 'provider' in v or 'model' in v:
                    # 优先从顶层获取值，保留 provider_config 中的其他值
                    pc = {
                        'provider': v.get('provider', 'anthropic'),
                        'model': v.get('model', 'claude-sonnet-4-5-20251001'),
                        'max_tokens': v.get('max_tokens', 8192),
                        'temperature': v.get('temperature', 0.7),
                        'top_p': v.get('top_p', 1.0),
                        'timeout': v.get('timeout', 60),
                        'api_key': v.get('api_key'),
                        'base_url': v.get('base_url'),
                        'enable_streaming': v.get('enable_streaming', True),
                        'enable_cache': v.get('enable_cache', True)
                    }
                    # 创建一个包含 provider_config 的 dict
                    v['provider_config'] = pc
                    # 移除顶层的 provider 相关字段
                    v.pop('provider', None)
                    v.pop('model', None)
                    v.pop('max_tokens', None)
                    v.pop('temperature', None)
                    v.pop('top_p', None)
                    v.pop('timeout', None)
            # 确保 provider_config 中的必需字段存在
            if 'provider_config' in v and isinstance(v['provider_config'], dict):
                pc = v['provider_config']
                # 保留 provider_config 中的值，只在缺失时使用顶层值
                pc.setdefault('provider', v.get('provider', 'anthropic'))
                pc.setdefault('model', v.get('model', 'claude-sonnet-4-5-20251001'))
        return v

    @model_validator(mode='after')
    def validate_provider_config_after(self) -> 'AgentConfig':
        """Post-init 处理 provider_config - 在 Pydantic 验证之后运行"""
        # 在 Pydantic 验证完成后处理 provider_config
        # 确保它是 LLMProviderConfig 对象
        if not isinstance(self.provider_config, LLMProviderConfig):
            # 如果不是 LLMProviderConfig，尝试创建
            if isinstance(self.provider_config, dict):
                if 'provider' not in self.provider_config or 'model' not in self.provider_config:
                    # 使用默认值
                    provider = self.provider_config.get('provider', 'anthropic')
                    model = self.provider_config.get('model', 'claude-sonnet-4-5-20251001')
                    self.provider_config = LLMProviderConfig(
                        provider=provider,
                        model=model,
                        max_tokens=self.provider_config.get('max_tokens', 8192),
                        temperature=self.provider_config.get('temperature', 0.7),
                        top_p=self.provider_config.get('top_p', 1.0),
                        timeout=self.provider_config.get('timeout', 60),
                        api_key=self.provider_config.get('api_key'),
                        base_url=self.provider_config.get('base_url'),
                        enable_streaming=self.provider_config.get('enable_streaming', True),
                        enable_cache=self.provider_config.get('enable_cache', True)
                    )
                else:
                    self.provider_config = LLMProviderConfig(**self.provider_config)
        return self

    @field_validator("memory_type", mode="before")
    @classmethod
    def validate_memory_type(cls, v: Any) -> str:
        """验证记忆类型"""
        if isinstance(v, str):
            return v
        return "user"

    def __init__(self, **kwargs):
        """初始化 AgentConfig"""
        # 注意：provider_config 的处理由 model_validator(mode='before') 在验证之前完成
        # 这里直接调用父类初始化
        super().__init__(**kwargs)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "name": self.name,
            "description": self.description,
            "provider": self.provider_config.provider,
            "model": self.provider_config.model,
            "max_tokens": self.provider_config.max_tokens,
            "temperature": self.provider_config.temperature,
            "top_p": self.provider_config.top_p,
            "timeout": self.timeout,
            "max_iterations": self.max_iterations,
            "enable_tools": self.enable_tools,
            "enable_memory": self.enable_memory,
            "memory_type": self.memory_type,
            "verbose": self.verbose,
            "stream": self.stream,
            "debug": self.debug
        }


class MemoryConfig(BaseModel):
    """Memory 配置"""
    memory_type: str = "user"
    storage_dir: str = ".claude/memory"
    max_memories: int = Field(default=100, ge=1, le=1000)
    summary_limit: int = Field(default=20, ge=1, le=100)
    compression_threshold: int = Field(default=50, ge=1, le=500)

    @field_validator("memory_type", mode="before")
    @classmethod
    def validate_memory_type(cls, v: Any) -> str:
        """验证记忆类型"""
        if isinstance(v, str):
            return v
        return "user"

    model_config = ConfigDict(extra="ignore")


class ToolConfig(BaseModel):
    """Tool 配置"""
    enable_tools: bool = True
    tool_whitelist: List[str] = Field(default_factory=list)
    command_blacklist: List[str] = Field(default_factory=[
        "rm", "rm -rf", "chmod", "chown",
        "systemctl", "docker", "kill"
    ])

    model_config = ConfigDict(extra="ignore")


class Config(BaseModel):
    """全局配置"""
    model_config = ConfigDict(arbitrary_types_allowed=True)

    config_type: ConfigType = ConfigType.BASE
    agent: AgentConfig = Field(default_factory=AgentConfig)
    memory: MemoryConfig = Field(default_factory=MemoryConfig)
    tools: ToolConfig = Field(default_factory=ToolConfig)

    @classmethod
    def get_template(cls) -> str:
        """获取配置模板"""
        template = """# Claude Code Agent Configuration

# Configuration Type
config_type = "base"  # Options: base, development, production, test

# Agent Configuration
agent = AgentConfig(
    name = "Claude Code Agent",
    description = "AI-powered code analysis and editing agent",

    # LLM Configuration
    provider = "anthropic",  # Options: anthropic, openai, ollama, gemini, openrouter
    model = "claude-sonnet-4-5-20251001",
    max_tokens = 8192,
    temperature = 0.7,
    top_p = 1.0,

    # Runtime Configuration
    max_iterations = 10,
    timeout = 120,
    verbose = false,
    stream = true,

    # Tool Configuration
    enable_tools = true,
    tool_names = [],  # Empty list = use all available tools

    # Memory Configuration
    enable_memory = true,
    memory_type = "user",  # Options: user, project, local, team
    memory_summary_limit = 20,

    # Feedback Configuration
    enable_feedback = true,

    # Debug
    debug = false
)

# Memory Configuration
memory = MemoryConfig(
    memory_type = "user",
    storage_dir = ".claude/memory",
    max_memories = 100,
    summary_limit = 20,
    compression_threshold = 50
)

# Tool Configuration
tools = ToolConfig(
    enable_tools = true,
    tool_whitelist = [],
    command_blacklist = [
        "rm", "rm -rf", "chmod", "chown",
        "systemctl", "docker", "kill"
    ]
)
"""
        return template

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "config_type": self.config_type.value,
            "agent": self.agent.to_dict(),
            "memory": self.memory.model_dump(),
            "tools": self.tools.model_dump()
        }

    def validate(self) -> List[str]:
        """验证配置"""
        errors = []

        # 验证 Provider
        if self.agent.provider_config.provider not in [
            "anthropic", "openai", "ollama", "gemini", "openrouter"
        ]:
            errors.append(
                f"Invalid provider: {self.agent.provider_config.provider}. "
                f"Valid values: anthropic, openai, ollama, gemini, openrouter"
            )

        # 验证 Model
        if not self.agent.provider_config.model:
            errors.append("Model is required")

        # 验证 Max Iterations
        if self.agent.max_iterations <= 0 or self.agent.max_iterations > 50:
            errors.append("Max iterations must be between 1 and 50")

        # 验证 Timeout
        if self.agent.timeout <= 10 or self.agent.timeout > 600:
            errors.append("Timeout must be between 10 and 600 seconds")

        # 验证 Temperature
        if not -1 <= self.agent.provider_config.temperature <= 2:
            errors.append("Temperature must be between -1 and 2")

        # 验证 Top P
        if not 0 <= self.agent.provider_config.top_p <= 1:
            errors.append("Top p must be between 0 and 1")

        return errors
