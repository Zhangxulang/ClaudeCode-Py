"""Execution Handler"""
import asyncio
from typing import Optional, List
from loguru import logger

from ...agent.runtime import AgentRuntime, AgentConfig
from ...services.SessionMemory import SessionMemoryManager
from ...services.extractMemories import MemoryExtractor


class ExecutionHandler:
    """执行处理器"""

    def __init__(self):
        self.session_manager = SessionMemoryManager()
        self.memory_extractor = MemoryExtractor()

    async def execute_with_session(
        self,
        prompt: str,
        session_id: Optional[str] = None,
        **agent_config
    ) -> List:
        """执行 Agent 并关联会话"""
        # 创建或获取会话
        if session_id:
            session = self.session_manager.get_session(session_id)
            if not session:
                session = self.session_manager.create_session(session_id)
        else:
            session = self.session_manager.create_session()

        # 创建 Agent 配置
        config = AgentConfig(**agent_config)
        runtime = AgentRuntime(config)

        try:
            # 执行 Agent
            messages = await runtime.execute(prompt)

            # 关闭会话
            self.session_manager.complete_session(session.session_id)

            # 导出记忆
            self.session_manager.export_to_global_memory(session.session_id)

            return messages

        except Exception as e:
            logger.error(f"❌ Execution failed: {e}")
            raise

    async def execute_batch(
        self,
        prompts: List[str],
        session_id: Optional[str] = None,
        **agent_config
    ) -> List[List]:
        """批量执行 Agent"""
        results = []

        for prompt in prompts:
            try:
                messages = await self.execute_with_session(
                    prompt,
                    session_id,
                    **agent_config
                )
                results.append(messages)
            except Exception as e:
                logger.error(f"❌ Batch execution failed for prompt '{prompt}': {e}")
                results.append([])

        return results

    def execute_sync(
        self,
        prompt: str,
        session_id: Optional[str] = None,
        **agent_config
    ) -> List:
        """同步执行 Agent（使用 asyncio.run）"""
        return asyncio.run(self.execute_with_session(prompt, session_id, **agent_config))

    async def execute_with_memory_context(
        self,
        prompt: str,
        session_id: Optional[str] = None,
        **agent_config
    ) -> List:
        """执行 Agent 并包含记忆上下文"""
        # 执行 Agent
        messages = await self.execute_with_session(prompt, session_id, **agent_config)

        # 如果没有会话，尝试从全局记忆获取上下文
        if not session_id:
            from ...memory.manager import MemoryManager
            memory_manager = MemoryManager()
            memories = memory_manager.get_top_k(5)

            if memories:
                # 添加记忆上下文到第一个消息
                if messages:
                    context_text = "\n".join([
                        f"Memory: {mem.content[:200]}"
                        for mem in memories
                    ])
                    messages[0].content = f"{context_text}\n\n{messages[0].content}"

        return messages

    def get_session_stats(self, session_id: str) -> dict:
        """获取会话统计"""
        return self.session_manager.get_session_stats(session_id)

    def list_sessions(self) -> List[str]:
        """列出所有会话"""
        return self.session_manager.get_all_sessions()

    def show_memory(self, session_id: Optional[str] = None) -> List:
        """显示记忆"""
        if session_id:
            session = self.session_manager.get_session(session_id)
            if not session:
                raise ValueError(f"Session not found: {session_id}")

            return session.export_as_memory()
        else:
            return self.session_manager.get_global_memory_summary()

    def export_to_file(
        self,
        data: List,
        filepath: str,
        format: str = "json"
    ) -> bool:
        """导出数据到文件"""
        try:
            if format == "json":
                import json
                with open(filepath, 'w', encoding='utf-8') as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)
            elif format == "text":
                with open(filepath, 'w', encoding='utf-8') as f:
                    f.write(str(data))
            else:
                raise ValueError(f"Unsupported format: {format}")

            logger.info(f"✅ Exported to {filepath}")
            return True

        except Exception as e:
            logger.error(f"❌ Export failed: {e}")
            return False
