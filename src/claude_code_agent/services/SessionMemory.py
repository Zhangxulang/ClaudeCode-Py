"""Session Memory Manager 服务"""
import time
from typing import Optional, List, Dict, Any
from loguru import logger

from ..models.message import Message
from ..models.memory import Memory, MemoryType
from ..memory.session_memory import SessionMemory
from ..memory.manager import MemoryManager


class SessionMemoryManager:
    """会话记忆管理器服务"""

    def __init__(self):
        self.sessions: Dict[str, SessionMemory] = {}
        self.global_memory = MemoryManager()

    def create_session(self, session_id: Optional[str] = None) -> SessionMemory:
        """创建新会话"""
        session_id = session_id or f"session_{int(time.time())}"

        if session_id in self.sessions:
            logger.warning(f"⚠️  Session already exists: {session_id}")
            return self.sessions[session_id]

        session = SessionMemory(session_id=session_id)
        self.sessions[session_id] = session

        logger.info(f"✅ Created session: {session_id}")
        return session

    def get_session(self, session_id: str) -> Optional[SessionMemory]:
        """获取会话"""
        return self.sessions.get(session_id)

    def add_message(
        self,
        session_id: str,
        message: Message
    ) -> None:
        """添加消息到会话"""
        session = self.get_session(session_id)
        if not session:
            session = self.create_session(session_id)

        session.add_message(message)

    def add_tool_call(
        self,
        session_id: str,
        tool_name: str,
        input_data: Dict[str, Any],
        result: Optional[Dict[str, Any]] = None
    ) -> None:
        """添加工具调用到会话"""
        session = self.get_session(session_id)
        if not session:
            return

        session.add_tool_call(tool_name, input_data, result)

    def complete_session(self, session_id: str) -> None:
        """完成会话"""
        session = self.get_session(session_id)
        if session:
            session.complete()

    def export_to_global_memory(
        self,
        session_id: str
    ) -> int:
        """导出会话到全局记忆"""
        session = self.get_session(session_id)
        if not session:
            logger.warning(f"⚠️  Session not found: {session_id}")
            return 0

        # 导出消息为记忆
        memories = session.export_as_memory()

        # 添加到全局记忆
        added = self.global_memory.add_memories(memories)

        logger.info(f"✅ Exported {added} memories from session {session_id}")
        return added

    def get_session_stats(self, session_id: str) -> Dict[str, Any]:
        """获取会话统计"""
        session = self.get_session(session_id)
        if not session:
            return {}

        return session.get_stats()

    def get_session_messages(
        self,
        session_id: str,
        message_types: Optional[List[str]] = None
    ) -> List[Message]:
        """获取会话消息"""
        session = self.get_session(session_id)
        if not session:
            return []

        if message_types:
            return session.filter_messages_by_type(message_types)

        return session.messages

    def get_session_memory_summary(
        self,
        session_id: str
    ) -> Dict[str, Any]:
        """获取会话记忆摘要"""
        session = self.get_session(session_id)
        if not session:
            return {}

        stats = session.get_stats()
        memories = session.export_as_memory()

        return {
            "session_id": session_id,
            **stats,
            "memory_count": len(memories)
        }

    def get_all_sessions(self) -> List[str]:
        """获取所有会话ID"""
        return list(self.sessions.keys())

    def get_global_memory_summary(self) -> Dict[str, Any]:
        """获取全局记忆摘要"""
        return self.global_memory.get_summary()

    def merge_sessions(
        self,
        source_session_id: str,
        target_session_id: str
    ) -> int:
        """合并会话"""
        source = self.get_session(source_session_id)
        target = self.get_session(target_session_id)

        if not source or not target:
            logger.error(f"❌ One or both sessions not found")
            return 0

        # 合并消息
        for msg in source.messages:
            target.add_message(msg)

        # 合并工具调用
        for tc in source.tool_calls:
            target.add_tool_call(
                tc["tool_name"],
                tc["input"],
                tc.get("result")
            )

        # 标记源会话为已合并
        source.complete()

        logger.info(f"✅ Merged session {source_session_id} into {target_session_id}")
        return len(source.messages) + len(source.tool_calls)

    def clear_session(self, session_id: str) -> bool:
        """清除会话"""
        if session_id not in self.sessions:
            return False

        # 保留会话但清除消息
        session = self.sessions[session_id]
        session.messages = []
        session.tool_calls = []

        logger.info(f"🗑️  Cleared session: {session_id}")
        return True

    def delete_session(self, session_id: str) -> bool:
        """删除会话"""
        if session_id not in self.sessions:
            return False

        del self.sessions[session_id]
        logger.info(f"🗑️  Deleted session: {session_id}")
        return True

    def get_active_sessions(self) -> List[str]:
        """获取活动会话"""
        active = []
        for session_id, session in self.sessions.items():
            if session.end_time is None:
                active.append(session_id)

        return active
