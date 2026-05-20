"""Agent Runtime 实现"""
import asyncio
import time
from typing import Any, Dict, List, Optional, Callable, AsyncGenerator
from dataclasses import dataclass, field
from loguru import logger
from ..config.types import LLMProviderConfig
from ..providers.base import LLMProvider, LLMProviderConfig as BaseProviderConfig, ProviderFactory

from ..models.message import (
    Message,
    UserMessage,
    AssistantMessage,
    SystemMessage,
    ContentType,
    ContentBlock,
    TextContent,
    ToolUseBlock,
    ToolResultBlock
)
from ..models.tool import (
    BaseTool,
    ToolExecutionContext,
    ToolResult,
    ToolCall,
)
from ..tools.dispatcher import ToolDispatcher
from ..tools.registry import ToolRegistry
from ..models.memory import Memory, MemoryType
from ..models.permission import ToolPermissionRules, create_permission_context
from ..services.memory import MemoryManager
from ..services.extractMemories import MemoryExtractor
from ..prompts.builder import PromptBuilder
from ..prompts.system import SystemPrompts
from .loop import AgentLoop


@dataclass
class AgentConfig:
    """Agent 配置"""
    name: str = "Claude Code Agent"
    description: str = "AI-powered code analysis and editing agent"

    # LLM 配置
    provider_config: LLMProviderConfig = field(default_factory=LLMProviderConfig)

    # 工具配置
    enable_tools: bool = True
    tool_names: List[str] = field(default_factory=list)

    # 记忆配置
    enable_memory: bool = True
    memory_type: MemoryType = MemoryType.USER_SCOPE
    memory_summary_limit: int = 20

    # 反馈配置
    enable_feedback: bool = True

    # 超时配置
    timeout: int = 120
    max_iterations: int = 10

    # 其他配置
    verbose: bool = True
    stream: bool = True

    def __init__(self, **kwargs):
        """初始化 AgentConfig - 支持直接传入 provider_config 或各个字段"""
        provider_config = kwargs.pop('provider_config', None)

        # 如果 provider_config 是 dict，立即转换为 LLMProviderConfig（Pydantic）
        if isinstance(provider_config, dict):
            pname = provider_config.get('provider') or provider_config.get('provider_name', 'anthropic')
            pbase_url = provider_config.get('base_url')
            if pname == 'ollama' and not pbase_url:
                pbase_url = 'http://localhost:11434'
            provider_config = LLMProviderConfig(
                provider=pname,
                model=provider_config.get('model', 'claude-sonnet-4-5-20251001'),
                max_tokens=provider_config.get('max_tokens', 8192),
                temperature=provider_config.get('temperature', 0.7),
                top_p=provider_config.get('top_p', 1.0),
                api_key=provider_config.get('api_key'),
                base_url=pbase_url,
                timeout=provider_config.get('timeout', 60),
                enable_streaming=provider_config.get('enable_streaming', True),
                enable_cache=provider_config.get('enable_cache', True),
            )

        if provider_config is None:
            # 尝试从 kwargs 创建 LLMProviderConfig
            if 'provider' in kwargs or 'model' in kwargs:
                api_key_val = kwargs.pop('api_key', None)
                base_url_val = kwargs.pop('base_url', None)
                provider_config = LLMProviderConfig(
                    provider=kwargs.pop('provider', 'anthropic'),
                    model=kwargs.pop('model', 'claude-sonnet-4-5-20251001'),
                    max_tokens=kwargs.pop('max_tokens', 8192),
                    temperature=kwargs.pop('temperature', 0.7),
                    top_p=kwargs.pop('top_p', 1.0),
                    timeout=kwargs.pop('timeout', 60),
                    api_key=api_key_val,
                    base_url=base_url_val,
                )
        self.provider_config = provider_config

        # Set all other fields
        for key, value in kwargs.items():
            setattr(self, key, value)

        # Set defaults for fields that might not be set
        if not hasattr(self, 'enable_tools'):
            self.enable_tools = True
        if not hasattr(self, 'tool_names'):
            self.tool_names = []
        if not hasattr(self, 'enable_memory'):
            self.enable_memory = True
        if not hasattr(self, 'memory_type'):
            self.memory_type = MemoryType.USER_SCOPE
        if not hasattr(self, 'memory_summary_limit'):
            self.memory_summary_limit = 20
        if not hasattr(self, 'enable_feedback'):
            self.enable_feedback = True
        if not hasattr(self, 'timeout'):
            self.timeout = 120
        if not hasattr(self, 'max_iterations'):
            self.max_iterations = 10
        if not hasattr(self, 'verbose'):
            self.verbose = True
        if not hasattr(self, 'stream'):
            self.stream = True


@dataclass
class AgentContext:
    """Agent 执行上下文"""
    # 基础信息
    agent_id: str
    current_step: int = 0
    total_steps: int = 0

    # 消息历史
    messages: List[Message] = field(default_factory=list)

    # 工具调用历史
    tool_calls: List[ToolCall] = field(default_factory=list)

    # 内存引用
    memory: Optional[Memory] = None

    # 配置
    config: AgentConfig = field(default_factory=AgentConfig)

    # 执行状态
    status: str = "initialized"
    error: Optional[str] = None

    # 元数据
    metadata: Dict[str, Any] = field(default_factory=dict)

    # 上下文注入
    system_prompt: Optional[str] = None
    user_prompt: Optional[str] = None

    # 执行计时
    start_time: Optional[float] = None
    end_time: Optional[float] = None

    # 增量内容（用于流式响应）
    incremental_outputs: List[str] = field(default_factory=list)

    def add_message(self, message: Message) -> None:
        """添加消息到历史"""
        self.messages.append(message)
        logger.debug(f"📝 Added message to history: {type(message).__name__}")

    def add_tool_call(self, tool_call: ToolCall) -> None:
        """添加工具调用记录"""
        self.tool_calls.append(tool_call)
        logger.debug(f"🔧 Added tool call to history: {tool_call.name}")

    def add_tool_result(self, tool_result: ToolResult, tool_call: ToolCall) -> None:
        """添加工具结果"""
        self.messages.append(ToolResultBlock(
            tool_use_id=tool_call.id,
            content=tool_result.content,
            is_error=not tool_result.success,
            metadata={}
        ))
        logger.debug(f"✅ Added tool result to history")

    def get_user_prompt(self) -> str:
        """获取用户提示词"""
        if self.user_prompt:
            return self.user_prompt

        # 从消息历史构建提示词
        prompt_parts = []
        for msg in self.messages:
            if msg.type == "user":
                content = msg.content if isinstance(msg.content, str) else ""
                prompt_parts.append(content)

        return "\n\n".join(prompt_parts) if prompt_parts else "Continue working on the task."

    def add_message(self, message: Message) -> None:
        """添加消息到历史"""
        self.messages.append(message)
        if self.config.verbose:
            logger.debug(f"📝 Added message to history: {type(message).__name__}")

    def get_system_prompt(self) -> str:
        """获取系统提示词"""
        if self.system_prompt:
            return self.system_prompt

        return SystemPrompts().get_prompt("base")

    def start_timer(self) -> None:
        """开始计时"""
        self.start_time = time.time()

    def stop_timer(self) -> None:
        """停止计时"""
        self.end_time = time.time()

    def get_duration_seconds(self) -> float:
        """获取执行时长（秒）"""
        if self.start_time and self.end_time:
            return self.end_time - self.start_time
        return 0.0

    def mark_step_complete(self, step_info: str) -> None:
        """标记步骤完成"""
        self.current_step += 1
        if self.config.verbose:
            logger.info(f"📊 Step {self.current_step}/{self.total_steps}: {step_info}")


class AgentRuntime:
    """Agent 运行时"""

    def __init__(self, config: Optional[AgentConfig] = None):
        self.config = config or AgentConfig()
        self.context = None
        self.loop = None
        self.tools: List[BaseTool] = []
        self.memory_manager = None
        self.memory_extractor = None
        self.prompt_builder = None
        self.llm_provider: Optional[LLMProvider] = None

        # 确保 provider_config 是 LLMProviderConfig 对象（而不是 dict）
        if isinstance(self.config.provider_config, dict):
            self.config.provider_config = LLMProviderConfig(**self.config.provider_config)

        # 初始化
        self._initialize()

    def _initialize(self) -> None:
        """初始化组件"""
        logger.info(f"🚀 Initializing Agent: {self.config.name}")

        # 创建上下文
        self.context = AgentContext(
            agent_id=f"agent_{int(time.time())}",
            config=self.config
        )

        # 初始化工具
        if self.config.enable_tools:
            self._initialize_tools()

        # 初始化记忆系统
        if self.config.enable_memory:
            self._initialize_memory_system()

        # 初始化提示词构建器
        self.prompt_builder = PromptBuilder()

        # 初始化 LLM Provider
        self._initialize_llm_provider()

        # 创建 Agent Loop
        self.loop = AgentLoop(self)

        logger.info(f"✅ Agent initialized: {self.config.name}")

    def _initialize_llm_provider(self) -> None:
        """初始化 LLM Provider"""
        try:
            # 检查 provider_config 是否存在且有效
            if not hasattr(self.config, 'provider_config') or not self.config.provider_config:
                logger.warning("⚠️  No LLM provider config found")
                self.llm_provider = None
                return

            provider_config = self.config.provider_config

            # 处理配置 - 可能是 dict 或对象
            if isinstance(provider_config, dict):
                # 如果是 dict，转换为 LLMProviderConfig
                provider_name = provider_config.get('provider', 'anthropic')
                provider_name = provider_config.get('provider_name', provider_name)

                # 对于 ollama，设置 base_url
                base_url = provider_config.get('base_url')
                if provider_name == 'ollama' and not base_url:
                    base_url = 'http://localhost:11434'

                provider_config = LLMProviderConfig(
                    provider=provider_name,
                    model=provider_config.get('model', 'claude-sonnet-4-5-20251001'),
                    max_tokens=provider_config.get('max_tokens', 8192),
                    temperature=provider_config.get('temperature', 0.7),
                    top_p=provider_config.get('top_p', 1.0),
                    api_key=provider_config.get('api_key'),
                    base_url=base_url,
                    timeout=provider_config.get('timeout', 60),
                    enable_streaming=provider_config.get('enable_streaming', True),
                    enable_cache=provider_config.get('enable_cache', True),
                )
                # 将转换后的对象写回 config，确保后续代码访问的是 LLMProviderConfig 而非 dict
                self.config.provider_config = provider_config

            # 检查必需字段
            if not hasattr(provider_config, 'model') or not provider_config.model:
                logger.warning("⚠️  LLM provider config missing model")
                self.llm_provider = None
                return

            # 创建 Provider 实例
            provider_name = getattr(provider_config, 'provider', 'anthropic')
            self.llm_provider = ProviderFactory.create(
                provider_name,
                provider_config
            )
            logger.info(f"✅ LLM Provider initialized: {self.llm_provider.name}")

        except Exception as e:
            logger.error(f"❌ Failed to initialize LLM provider: {e}")
            self.llm_provider = None
            raise

    def _initialize_tools(self) -> None:
        """初始化工具"""
        try:
            # 获取所有可用工具名称
            available_tools = ToolRegistry.list_tools()

            # 如果有指定工具名称，只使用这些工具
            if self.config.tool_names:
                selected_tools = [
                    t for t in available_tools
                    if t in self.config.tool_names
                ]
                logger.info(f"🔧 Using {len(selected_tools)} selected tools")
            else:
                selected_tools = available_tools
                logger.info(f"🔧 Using {len(selected_tools)} available tools")

            # 创建工具实例
            for tool_name in selected_tools:
                try:
                    tool = ToolRegistry.get(tool_name)
                    if tool:
                        self.tools.append(tool)
                        logger.debug(f"✅ Initialized tool: {tool_name}")
                except Exception as e:
                    logger.error(f"❌ Failed to initialize tool {tool_name}: {e}")

            logger.info(f"✅ Tools initialized: {len(self.tools)} tools loaded")

        except Exception as e:
            logger.error(f"❌ Failed to initialize tools: {e}")

    def _initialize_memory_system(self) -> None:
        """初始化记忆系统"""
        try:
            from ..services.memory import MemoryManager
            from ..memory.manager import MemoryConfig

            # 创建 MemoryConfig
            config = MemoryConfig(
                memory_type=self.config.memory_type,
                summary_limit=self.config.memory_summary_limit
            )

            self.memory_manager = MemoryManager(config=config)

            self.memory_extractor = MemoryExtractor()

            logger.info(f"✅ Memory system initialized: {self.config.memory_type.value}")

        except Exception as e:
            logger.error(f"❌ Failed to initialize memory system: {e}")

    async def execute(
        self,
        user_input: str,
        **kwargs
    ) -> List[Message]:
        """执行 Agent"""
        logger.info(f"🚀 Starting Agent execution: {self.config.name}")

        # 设置执行状态
        self.context.status = "running"
        self.context.start_timer()

        try:
            # 添加用户消息
            user_message = UserMessage(
                content=user_input,
                metadata={"input_type": "user_prompt"}
            )
            self.context.add_message(user_message)

            # 执行 Agent Loop
            self.context.total_steps = self.config.max_iterations
            messages = await self.loop.run()

            # 停止计时
            self.context.stop_timer()

            # 记录执行时长
            duration = self.context.get_duration_seconds()
            logger.info(f"✅ Agent execution completed in {duration:.2f}s")

            # 提取记忆
            if self.config.enable_memory and self.memory_extractor:
                await self._extract_and_store_memories()

            # 更新状态
            self.context.status = "completed"
            self.context.metadata["duration_seconds"] = duration
            self.context.metadata["tool_calls"] = len(self.context.tool_calls)

            return self.context.messages

        except Exception as e:
            logger.error(f"❌ Agent execution failed: {e}")
            self.context.status = "failed"
            self.context.error = str(e)

            # 添加错误消息
            error_message = AssistantMessage(
                content=f"❌ Agent execution failed: {str(e)}",
                metadata={"error_type": type(e).__name__}
            )
            self.context.add_message(error_message)

            raise

        finally:
            # 清理资源
            await self._cleanup()

    async def _extract_and_store_memories(self) -> None:
        """提取并存储记忆"""
        try:
            logger.debug(f"🔍 Starting memory extraction from {len(self.context.messages)} messages")
            # 提取记忆
            memories = await self.memory_extractor.extract_from_messages(
                self.context.messages
            )
            logger.debug(f"🔍 Extracted {len(memories)} memories")

            if memories:
                # 存储记忆
                result = self.memory_manager.add_memories(memories)
                logger.info(f"✅ Extracted and stored {len(memories)} memories ({result} added)")

        except Exception as e:
            import traceback
            logger.error(f"❌ Failed to extract/store memories: {e}")
            logger.error(f"❌ Traceback: {traceback.format_exc()}")

    async def _cleanup(self) -> None:
        """清理资源"""
        # 关闭工具
        for tool in self.tools:
            try:
                if hasattr(tool, 'cleanup'):
                    await tool.cleanup()
            except Exception as e:
                logger.warning(f"⚠️  Tool cleanup warning: {e}")

    def get_context(self) -> AgentContext:
        """获取执行上下文"""
        return self.context

    def register_pre_execute_hook(
        self,
        hook: Callable
    ) -> None:
        """注册预执行钩子"""
        if self.loop:
            self.loop.add_pre_execute_hook(hook)

    def register_post_execute_hook(
        self,
        hook: Callable
    ) -> None:
        """注册后执行钩子"""
        if self.loop:
            self.loop.add_post_execute_hook(hook)

    async def stream_response(
        self,
        user_input: str
    ) -> AsyncGenerator[str, None]:
        """流式响应生成器"""
        # 这里可以实现流式输出
        messages = await self.execute(user_input)
        for msg in messages:
            content = msg.content if isinstance(msg.content, str) else ""
            yield content


AsyncGenerator = type("AsyncGenerator", (), {})
