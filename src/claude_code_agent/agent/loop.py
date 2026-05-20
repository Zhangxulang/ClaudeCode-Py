"""Agent 执行循环实现"""
import asyncio
import json
from typing import Any, Dict, List, Optional, Callable, AsyncGenerator
from uuid import uuid4
from loguru import logger

from ..models.message import (
    Message,
    AssistantMessage,
    SystemMessage,
    TextContent,
    ToolUseBlock,
    ToolResultBlock,
    ContentType
)
from ..models.tool import (
    BaseTool,
    ToolExecutionContext,
    ToolResult,
    ToolCall
)
from ..tools.dispatcher import ToolDispatcher, get_tool_dispatcher
from ..tools.registry import ToolRegistry
from ..models.memory import Memory, MemorySummary
from ..providers.base import LLMProvider, ChatCompletionRequest, Message as LLMMessage
# Import runtime classes later to avoid circular import
AgentConfig: Any
AgentContext: Any
AgentRuntime: Any


class AgentLoop:
    """Agent 执行循环"""

    def __init__(self, runtime: 'AgentRuntime'):
        self.runtime = runtime
        self.context = runtime.context
        self.config = runtime.config
        self.tools = runtime.tools

        # 钩子
        self.pre_execute_hooks: List[Callable] = []
        self.post_execute_hooks: List[Callable] = []

    def add_pre_execute_hook(self, hook: Callable) -> None:
        """添加预执行钩子"""
        self.pre_execute_hooks.append(hook)
        logger.debug(f"➕ Added pre-execute hook: {hook.__name__}")

    def add_post_execute_hook(self, hook: Callable) -> None:
        """添加后执行钩子"""
        self.post_execute_hooks.append(hook)
        logger.debug(f"➕ Added post-execute hook: {hook.__name__}")

    async def run(self) -> List[Message]:
        """运行 Agent 循环"""
        logger.info(f"🔄 Starting Agent loop: {self.config.name}")

        try:
            # 1. 构建初始消息
            initial_messages = await self._build_initial_messages()

            # 2. 执行循环
            messages = await self._execute_loop(initial_messages)

            # 3. 返回结果
            return messages

        except Exception as e:
            logger.error(f"❌ Agent loop failed: {e}")
            raise

    async def _build_initial_messages(self) -> List[Message]:
        """构建初始消息"""
        messages = []

        # 添加系统消息
        system_message = SystemMessage(
            content=self.context.get_system_prompt()
        )
        messages.append(system_message)

        # 添加用户提示词
        user_prompt = self.context.get_user_prompt()
        user_message = AssistantMessage(
            content=user_prompt,
            metadata={"input_type": "user_prompt"}
        )
        messages.append(user_message)

        return messages

    async def _execute_loop(
        self,
        messages: List[Message]
    ) -> List[Message]:
        """执行执行循环"""
        # 存储所有消息
        all_messages = messages.copy()
        self.context.messages = all_messages

        try:
            # 获取可用工具
            available_tools = ToolRegistry.list_tools()

            # 执行多轮交互
            for iteration in range(self.config.max_iterations):
                self.context.mark_step_complete(f"Iteration {iteration + 1}")

                # 获取工具建议
                tool_suggestions = await self._get_tools_suggestions()

                # 构建包含工具建议的消息
                enhanced_messages = await self._enhance_with_tools_suggestions(
                    all_messages,
                    tool_suggestions
                )

                # 调用 LLM 获取响应
                response = await self._call_llm(enhanced_messages)

                # 添加助手消息
                self.context.add_message(response)

                # Debug: log the full response
                logger.debug(f"📥 LLM response type: {type(response.content)}")
                if isinstance(response.content, str):
                    logger.debug(f"📥 LLM response text: {response.content[:200]}")
                elif isinstance(response.content, list):
                    logger.debug(f"📥 LLM response blocks: {len(response.content)} blocks")
                    for i, block in enumerate(response.content):
                        logger.debug(f"  Block {i}: {type(block).__name__} - {block}")

                # 检查是否有工具调用
                tool_blocks = [
                    b for b in response.content
                    if isinstance(b, ToolUseBlock)
                ]

                if tool_blocks:
                    # 有工具调用，执行它们
                    logger.info(f"🔧 Executing {len(tool_blocks)} tool calls")
                    await self._execute_tool_calls(tool_blocks)
                else:
                    # 没有工具调用，检查是否需要结束
                    if iteration == 0:
                        # 第一轮没有工具调用，可能是因为任务简单
                        logger.debug("⚠️  No tool calls in first iteration - task might be simple")
                    else:
                        # 后续轮次没有工具调用，结束循环
                        logger.info("✅ No tool calls, finishing loop")
                        break

                # 检查是否达到最大迭代次数
                if iteration >= self.config.max_iterations - 1:
                    logger.warning(f"⚠️  Reached max iterations ({self.config.max_iterations})")
                    break

            return all_messages

        except asyncio.CancelledError:
            logger.warning("⚠️  Agent loop cancelled")
            raise
        except Exception as e:
            logger.error(f"❌ Agent loop error: {e}")
            raise

    async def _get_tools_suggestions(self) -> List[Dict[str, Any]]:
        """获取工具建议"""
        try:
            # 检查是否有 LLM Provider
            if not self.runtime.llm_provider:
                logger.debug("⚠️  No LLM provider available, skipping tool suggestions")
                return []

            # 获取可用工具列表
            available_tools = ToolRegistry.list_tools()
            if not available_tools:
                logger.debug("⚠️  No tools available, skipping tool suggestions")
                return []

            # 构建工具建议提示
            tools_list = ", ".join(available_tools)

            # 构建消息
            messages = [
                LLMMessage.system(
                    f"You are an AI code agent with access to the following tools: {tools_list}. "
                    f"Based on the current context and conversation history, you MUST suggest ONE tool that would be most helpful next. "
                    f"IMPORTANT: You must output a tool suggestion in this exact JSON format:\n"
                    f'{{\n  "tool_name": "the_exact_tool_name",\n  "reasoning": "brief explanation"\n}}\n\n'
                    f"Available tools: {tools_list}\n\n"
                    "Example: {\"tool_name\": \"file_read\", \"reasoning\": \"I need to read the source code to understand the structure\"}\n\n"
                    "If no tool is needed, respond with: {\"tool_name\": \"\", \"reasoning\": \"No tool needed\"}"
                ),
                LLMMessage.user(self.context.get_user_prompt())
            ]

            # 添加 recent context (last 10 messages)
            recent_messages = self.context.messages[-10:]
            for msg in recent_messages:
                if msg.type == "user":
                    messages.append(LLMMessage.user(msg.content))
                elif msg.type == "assistant":
                    messages.append(LLMMessage.assistant(msg.content))

            # 调用 LLM 获取工具建议
            request = ChatCompletionRequest(
                messages=messages,
                max_tokens=150,
                temperature=0.3
            )

            logger.debug(f"🔍 Getting tool suggestions from LLM...")
            logger.debug(f"📋 Available tools: {', '.join(available_tools)}")
            logger.debug(f"📝 User prompt: {self.context.get_user_prompt()[:100]}...")

            response = await self.runtime.llm_provider.chat_completion(request)

            logger.debug(f"📤 LLM response content: {response.content[:500] if response.content else 'empty'}")

            # 解析响应获取工具建议
            suggestions = self._parse_tool_suggestions(response.content, available_tools)

            if suggestions:
                logger.info(f"🔧 Received {len(suggestions)} tool suggestions: {', '.join([s['tool_name'] for s in suggestions])}")
            else:
                logger.debug("ℹ️  No tool suggestions from LLM")

            return suggestions

        except Exception as e:
            logger.error(f"❌ Failed to get tools suggestions: {e}")
            return []

    def _parse_tool_suggestions(self, response: str, available_tools: List[str]) -> List[Dict[str, Any]]:
        """解析 LLM 响应中的工具建议"""
        import json
        import re

        suggestions = []
        response_lower = response.lower()
        response_stripped = response.strip()

        # 方法1: 尝试直接解析整个 JSON
        try:
            if response_stripped.startswith('{'):
                data = json.loads(response_stripped)
                if isinstance(data, dict):
                    if 'tool_name' in data and 'reasoning' in data:
                        tool_name = data['tool_name']
                        if tool_name in available_tools:
                            suggestions.append({
                                'tool_name': tool_name,
                                'reasoning': data.get('reasoning', '')
                            })
                    return suggestions
                elif isinstance(data, list):
                    for item in data:
                        if isinstance(item, dict) and 'tool_name' in item:
                            tool_name = item['tool_name']
                            if tool_name in available_tools:
                                suggestions.append({
                                    'tool_name': tool_name,
                                    'reasoning': item.get('reasoning', '')
                                })
                    return suggestions
        except json.JSONDecodeError:
            pass

        # 方法2: 提取JSON代码块
        json_blocks = re.findall(r'```(?:json)?\s*(\{[^}]+\})\s*```', response, re.DOTALL)
        for json_str in json_blocks:
            try:
                data = json.loads(json_str)
                if isinstance(data, dict) and 'tool_name' in data:
                    tool_name = data['tool_name']
                    if tool_name in available_tools:
                        return [{
                            'tool_name': tool_name,
                            'reasoning': data.get('reasoning', '')
                        }]
            except json.JSONDecodeError:
                continue

        # 方法3: 查找tool_name字段
        tool_name_matches = re.findall(r'"tool_name"\s*:\s*"([^"]+)"', response, re.IGNORECASE)
        if tool_name_matches:
            for tool_name in tool_name_matches:
                if tool_name in available_tools:
                    suggestions.append({
                        'tool_name': tool_name,
                        'reasoning': f'Extracted from response: {tool_name}'
                    })
            return suggestions[:3]

        # 方法4: 查找键值对形式的工具名（例如: "bash": ...）
        # 查找所有键名模式
        patterns = [
            r'"(\w+)"\s*:\s*"\w+',  # "tool_name": "value"
            r'(\w+)\s*:\s*"[a-z_]+"',  # "value": "tool_name"
        ]

        for pattern in patterns:
            matches = re.findall(pattern, response)
            for match in matches:
                if match in available_tools and match not in [s['tool_name'] for s in suggestions]:
                    suggestions.append({
                        'tool_name': match,
                        'reasoning': f'Found as potential tool: {match}'
                    })

        if suggestions:
            return suggestions[:3]

        # 方法5: 直接查找匹配的工具名
        for tool in available_tools:
            if tool.lower() in response_lower:
                # 检查是否是真正的匹配（而不是在其他上下文中）
                escaped_tool = re.escape(tool)
                if re.search(rf'\b{escaped_tool}\b', response, re.IGNORECASE):
                    if tool not in [s['tool_name'] for s in suggestions]:
                        suggestions.append({
                            'tool_name': tool,
                            'reasoning': f'Explicitly mentioned in response: {tool}'
                        })

        # 方法6: 查找冒号后的工具名
        lines = response.split('\n')
        for line in lines:
            if ':' in line and not line.strip().startswith('#'):
                parts = line.split(':', 1)
                if len(parts) == 2:
                    key = parts[0].strip()
                    value = parts[1].strip()
                    # 如果值看起来像一个工具名
                    if value in available_tools and key not in [s['tool_name'] for s in suggestions]:
                        suggestions.append({
                            'tool_name': value,
                            'reasoning': f'Found at {key}: {value}'
                        })

        return suggestions[:3]  # 最多返回3个建议

    async def _enhance_with_tools_suggestions(
        self,
        messages: List[Message],
        tool_suggestions: List[Dict[str, Any]]
    ) -> List[Message]:
        """增强消息，添加工具建议"""
        enhanced_messages = messages.copy()

        # 构建工具建议提示
        if tool_suggestions:
            tool_hint = "\n\n" + "=" * 60 + "\n"
            tool_hint += "🔧 REQUIRED: Make a Tool Call\n"
            tool_hint += "=" * 60 + "\n\n"
            tool_hint += "You MUST use one of the suggested tools below:\n\n"

            for suggestion in tool_suggestions:
                tool_hint += f"Tool: {suggestion['tool_name']}\n"
                tool_hint += f"Reasoning: {suggestion.get('reasoning', '')}\n\n"

            tool_hint += "CRITICAL: Respond ONLY with a tool call in this exact JSON format:\n"
            tool_hint += '{"tool_name": "tool_name", "parameters": {}}\n\n'
            tool_hint += "Do NOT include any other text. No explanations. No markdown formatting.\n"
            tool_hint += "=" * 60 + "\n"

            # 添加到最新消息
            latest_message = enhanced_messages[-1]
            if isinstance(latest_message.content, str):
                enhanced_messages[-1] = AssistantMessage(
                    content=latest_message.content + tool_hint,
                    metadata=latest_message.metadata
                )
            else:
                # 如果是 content blocks，转换为字符串后拼接
                content_str = ""
                for block in latest_message.content:
                    if isinstance(block, str):
                        content_str += block
                    else:
                        # 尝试获取 block 的 text 或 content
                        content_str += getattr(block, 'text', str(block))
                enhanced_messages[-1] = AssistantMessage(
                    content=content_str + tool_hint,
                    metadata=latest_message.metadata
                )

        return enhanced_messages

    async def _enhance_with_available_tools(
        self,
        messages: List[Message],
        available_tools: List[str]
    ) -> List[Message]:
        """增强消息，添加工具使用指导"""
        enhanced_messages = messages.copy()

        # 构建简化的工具提示
        tool_info = "\n\n"
        tool_info += "Use tools if needed to complete your task. "
        tool_info += "Format: {\"tool_name\": \"tool_name\", \"parameters\": {...}}\n"
        tool_info += "After using a tool, you will see the tool result. "
        tool_info += "Use the results to continue your task or make decisions.\n"

        # 只添加关键工具
        key_tools = [t for t in available_tools if t in ['file_write', 'file_read', 'bash', 'glob']]
        if key_tools:
            tool_info += f"Available: {', '.join(key_tools)}\n"

        # 添加到最新消息
        latest_message = enhanced_messages[-1]
        message_metadata = getattr(latest_message, 'metadata', {})
        if isinstance(latest_message.content, str):
            enhanced_messages[-1] = AssistantMessage(
                content=latest_message.content + tool_info,
                metadata=message_metadata
            )
        else:
            # 如果是 content blocks，转换为字符串后拼接
            content_str = ""
            for block in latest_message.content:
                if isinstance(block, str):
                    content_str += block
                else:
                    # 尝试获取 block 的 text 或 content
                    content_str += getattr(block, 'text', str(block))
            enhanced_messages[-1] = AssistantMessage(
                content=content_str + tool_info,
                metadata=message_metadata
            )

        return enhanced_messages
    def _parse_text_tool_calls(self, text: str) -> List[Dict[str, Any]]:
        """从 LLM 响应文本中解析 JSON 格式的工具调用（原生 tool_calling 的回退方案）

        解析格式: {"tool_name": "xxx", "parameters": {...}}
        """
        import json
        import re

        tool_calls = []
        if not text:
            return tool_calls

        # 方法1: 尝试直接解析整个文本为 JSON
        stripped = text.strip()
        try:
            if stripped.startswith('{') and '"tool_name"' in stripped:
                data = json.loads(stripped)
                if isinstance(data, dict) and 'tool_name' in data and data['tool_name']:
                    tool_calls.append(data)
                    return tool_calls
        except (json.JSONDecodeError, ValueError):
            pass

        # 方法2: 用正则从文本中提取 JSON 对象
        brace_depth = 0
        json_start = -1
        for i, ch in enumerate(text):
            if ch == '{':
                if json_start == -1:
                    json_start = i
                brace_depth += 1
            elif ch == '}':
                brace_depth -= 1
                if brace_depth == 0 and json_start != -1:
                        try:
                            candidate = text[json_start:i+1]
                            data = json.loads(candidate)
                            if isinstance(data, dict) and 'tool_name' in data and data.get('tool_name'):
                                tool_calls.append(data)
                                json_start = -1
                                continue
                        except (json.JSONDecodeError, ValueError):
                            pass
                        json_start = -1
            elif ch in ('\n', '\r', ' ') and json_start == -1:
                continue

        return tool_calls

    def _get_tool_definitions(self) -> List[Dict[str, Any]]:
        """获取工具定义（OpenAI 格式）"""
        tool_defs = []
        for tool in self.tools:
            schema = tool.input_json_schema
            if schema is None:
                schema = {"type": "object", "properties": {}}
            tool_defs.append({
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": schema
                }
            })
        return tool_defs

    async def _call_llm(
        self,
        messages: List[Message]
    ) -> AssistantMessage:
        """调用 LLM 获取响应"""
        try:
            # 检查是否有 LLM Provider
            if not self.runtime.llm_provider:
                logger.warning("⚠️  No LLM provider available, returning default response")
                return AssistantMessage(
                    content="I'm unable to process this request as the LLM provider is not configured.",
                    metadata={"error": "no_llm_provider"}
                )

            # 转换消息格式
            llm_messages = []
            for msg in messages:
                if msg.type == "user":
                    llm_messages.append(LLMMessage.user(msg.content))
                elif msg.type == "assistant":
                    llm_messages.append(LLMMessage.assistant(msg.content))
                elif msg.type == "system":
                    llm_messages.append(LLMMessage.system(msg.content))
                elif hasattr(msg, 'type') and msg.type == ContentType.TOOL_RESULT:
                    # 处理工具结果
                    tool_result_block = msg
                    result_text = f"Tool result: {tool_result_block.content}"
                    # 如果有退出码，添加到结果中
                    if hasattr(tool_result_block, 'exit_code') and tool_result_block.exit_code is not None:
                        result_text += f" (exit code: {tool_result_block.exit_code})"
                    if tool_result_block.is_error:
                        result_text = f"❌ {result_text}"
                    llm_messages.append(LLMMessage.assistant(result_text))

            # 构建请求
            # 检查是否包含工具建议
            has_tool_suggestions = any(
                "### Available Tools for This Task" in str(msg.content)
                for msg in messages
                if msg.type == "assistant"
            )

            request = ChatCompletionRequest(
                messages=llm_messages,
                max_tokens=self.runtime.config.provider_config.max_tokens if hasattr(self.runtime.config, 'provider_config') else 8192,
                temperature=0.1 if has_tool_suggestions else self.runtime.config.provider_config.temperature if hasattr(self.runtime.config, 'provider_config') else 0.7,
                top_p=self.runtime.config.provider_config.top_p if hasattr(self.runtime.config, 'provider_config') else 1.0,
                tools=self._get_tool_definitions(),
                stream=False
            )

            logger.debug(f"🤖 Calling LLM with {len(llm_messages)} messages, {len(request.tools)} tool defs...")
            response = await self.runtime.llm_provider.chat_completion(request)

            # 解析工具调用
            tool_blocks = []
            if response.tool_calls:
                logger.debug(f"🔧 LLM returned {len(response.tool_calls)} native tool calls")
                for tc in response.tool_calls:
                    func = tc.get("function", {})
                    tool_blocks.append(ToolUseBlock(
                        tool_use_id=tc.get("id", f"toolu_{uuid4().hex}"),
                        name=func.get("name", ""),
                        input=json.loads(func.get("arguments", "{}")) if isinstance(func.get("arguments"), str) else func.get("arguments", {})
                    ))

            # 回退方案：如果原生 tool_calls 为空，尝试从响应文本中解析 JSON 格式工具调用
            # 适用于 llama3:8b 等不支持原生 tool calling 的模型
            if not tool_blocks and response.content:
                text_tool_calls = self._parse_text_tool_calls(response.content)
                for tc in text_tool_calls:
                    tool_blocks.append(ToolUseBlock(
                        tool_use_id=f"toolu_{uuid4().hex}",
                        name=tc.get("tool_name", ""),
                        input=tc.get("parameters", {})
                    ))
                if text_tool_calls:
                    logger.info(f"🔧 Parsed {len(text_tool_calls)} text-format tool calls from response")

            # 构建 content blocks
            content_blocks = []
            if response.content:
                content_blocks.append(TextContent(text=response.content))
            content_blocks.extend(tool_blocks)

            # 返回 AssistantMessage
            return AssistantMessage(
                content=content_blocks if tool_blocks else response.content,
                metadata={
                    "model": response.model,
                    "finish_reason": response.finish_reason,
                    "usage": response.usage,
                    "tool_calls": response.tool_calls
                }
            )

        except Exception as e:
            logger.error(f"❌ Failed to call LLM: {e}")
            raise

    async def _execute_tool_calls(
        self,
        tool_blocks: List[ToolUseBlock]
    ) -> None:
        """执行工具调用"""
        logger.info(f"🔧 Executing {len(tool_blocks)} tool calls")

        for tool_block in tool_blocks:
            # 创建工具调用
            tool_call = ToolCall(
                id=tool_block.id,
                name=tool_block.name,
                input=tool_block.input
            )

            self.context.add_tool_call(tool_call)

            # 运行预执行钩子
            await self._run_pre_execute_hooks(tool_call)

            # 执行工具
            try:
                tool_result = await self._execute_tool(tool_call)
                self.context.add_tool_result(tool_result, tool_call)

            except Exception as e:
                error_result = ToolResult.failure(str(e))
                self.context.add_tool_result(error_result, tool_call)
                logger.error(f"❌ Tool execution error: {e}")

            # 运行后执行钩子
            await self._run_post_execute_hooks(tool_call)

    async def _execute_tool(self, tool_call: ToolCall) -> ToolResult:
        """执行单个工具"""
        try:
            # 使用全局 tool dispatcher
            dispatcher = get_tool_dispatcher()

            # 创建执行上下文
            execution_context = self._create_execution_context()

            # 调度工具执行
            logger.debug(f"🔧 Executing tool via dispatcher: {tool_call.name}")
            result = await dispatcher.dispatch(
                tool_call=tool_call,
                context=execution_context
            )

            return result

        except Exception as e:
            logger.error(f"❌ Tool execution failed: {e}")
            return ToolResult.failure(f"❌ Tool execution failed: {e}")

    def _create_execution_context(self) -> ToolExecutionContext:
        """创建执行上下文"""
        return ToolExecutionContext(
            cwd=os.getcwd(),
            messages=self.context.messages,
            metadata={
                "agent_id": self.context.agent_id,
                "iteration": self.context.current_step
            }
        )

    async def _run_pre_execute_hooks(
        self,
        tool_call: ToolCall
    ) -> None:
        """运行预执行钩子"""
        for hook in self.pre_execute_hooks:
            try:
                if asyncio.iscoroutinefunction(hook):
                    await hook(tool_call, self.context)
                else:
                    hook(tool_call, self.context)
            except Exception as e:
                logger.error(f"❌ Pre-execute hook error: {e}")

    async def _run_post_execute_hooks(
        self,
        tool_call: ToolCall
    ) -> None:
        """运行后执行钩子"""
        for hook in self.post_execute_hooks:
            try:
                if asyncio.iscoroutinefunction(hook):
                    await hook(tool_call, self.context)
                else:
                    hook(tool_call, self.context)
            except Exception as e:
                logger.error(f"❌ Post-execute hook error: {e}")

    def stream(
        self,
        messages: List[Message]
    ) -> AsyncGenerator[str, None]:
        """流式输出"""
        # 这里可以实现流式输出
        for msg in messages:
            content = msg.content if isinstance(msg.content, str) else ""
            yield content


import os
