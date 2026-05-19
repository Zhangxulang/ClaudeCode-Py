"""Session Handler"""
from typing import Optional
from loguru import logger


from ...services.SessionMemory import SessionMemoryManager


class SessionHandler:
    """会话处理器"""

    def __init__(self):
        self.session_manager = SessionMemoryManager()

    def create_session(
        self,
        session_id: Optional[str] = None
    ) -> str:
        """创建新会话"""
        session = self.session_manager.create_session(session_id)
        logger.info(f"✅ Session created: {session.session_id}")
        return session.session_id

    def get_session(self, session_id: str):
        """获取会话"""
        session = self.session_manager.get_session(session_id)
        if not session:
            logger.warning(f"⚠️  Session not found: {session_id}")
            return None
        return session

    def list_sessions(self) -> list:
        """列出所有会话"""
        sessions = self.session_manager.get_all_sessions()

        if not sessions:
            logger.info("No sessions found.")
            return []

        table_data = []
        for session_id in sessions:
            stats = self.session_manager.get_session_stats(session_id)
            session = self.session_manager.get_session(session_id)

            table_data.append({
                "id": session_id,
                "duration": f"{stats.get('duration_seconds', 0):.2f}s",
                "messages": stats.get("message_count", 0),
                "tools": stats.get("tool_call_count", 0),
                "tools_used": ", ".join(stats.get("tools_used", []))
            })

        return table_data

    def complete_session(self, session_id: str) -> bool:
        """完成会话"""
        session = self.session_manager.get_session(session_id)
        if not session:
            logger.error(f"❌ Session not found: {session_id}")
            return False

        self.session_manager.complete_session(session_id)
        logger.info(f"✅ Session completed: {session_id}")
        return True

    def delete_session(self, session_id: str) -> bool:
        """删除会话"""
        if not self.session_manager.delete_session(session_id):
            logger.error(f"❌ Failed to delete session: {session_id}")
            return False

        logger.info(f"✅ Session deleted: {session_id}")
        return True

    def clear_session(self, session_id: str) -> bool:
        """清除会话"""
        if not self.session_manager.clear_session(session_id):
            logger.error(f"❌ Failed to clear session: {session_id}")
            return False

        logger.info(f"✅ Session cleared: {session_id}")
        return True

    def merge_sessions(
        self,
        source_id: str,
        target_id: str
    ) -> bool:
        """合并会话"""
        merged = self.session_manager.merge_sessions(source_id, target_id)
        if merged > 0:
            logger.info(f"✅ Merged {merged} items from {source_id} to {target_id}")
            return True
        return False

    def get_session_stats(self, session_id: str) -> dict:
        """获取会话统计"""
        return self.session_manager.get_session_stats(session_id)

    def export_session(
        self,
        session_id: str,
        filepath: Optional[str] = None
    ) -> bool:
        """导出会话"""
        session = self.session_manager.get_session(session_id)
        if not session:
            logger.error(f"❌ Session not found: {session_id}")
            return False

        if not filepath:
            filepath = f"{session_id}_session.json"

        # 序列化会话数据
        session_data = {
            "session_id": session.session_id,
            "start_time": session.start_time,
            "end_time": session.end_time,
            "messages": [
                {
                    "type": msg.type,
                    "content": msg.content,
                    "metadata": msg.metadata
                }
                for msg in session.messages
            ],
            "tool_calls": session.tool_calls
        }

        try:
            import json
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(session_data, f, indent=2, ensure_ascii=False)

            logger.info(f"✅ Session exported to: {filepath}")
            return True

        except Exception as e:
            logger.error(f"❌ Failed to export session: {e}")
            return False

    def import_session(
        self,
        filepath: str,
        session_id: Optional[str] = None
    ) -> bool:
        """导入会话"""
        try:
            import json
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)

            session_id = session_id or data.get("session_id")

            session = self.session_manager.create_session(session_id)
            session.messages = []
            session.tool_calls = []

            for msg_data in data.get("messages", []):
                session.messages.append(
                    Message(
                        type=msg_data["type"],
                        content=msg_data["content"],
                        metadata=msg_data.get("metadata")
                    )
                )

            for tc_data in data.get("tool_calls", []):
                session.tool_calls.append(tc_data)

            session.start_time = data.get("start_time", time.time())
            session.end_time = data.get("end_time")

            logger.info(f"✅ Session imported from: {filepath}")
            return True

        except Exception as e:
            logger.error(f"❌ Failed to import session: {e}")
            return False

    def get_active_sessions(self) -> list:
        """获取活动会话"""
        return self.session_manager.get_active_sessions()
