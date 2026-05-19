"""Session Memory 实现"""
import json
import time
from typing import Any, Dict, List, Optional
from pathlib import Path
from loguru import logger

from ..models.message import Message
from ..models.memory import Memory, MemoryType


class SessionMemory:
    """会话记忆管理"""

    def __init__(
        self,
        session_id: Optional[str] = None,
        storage_dir: str = ".claude/sessions"
    ):
        self.session_id = session_id or f"session_{int(time.time())}"
        self.storage_dir = Path(storage_dir)
        self.storage_path = self.storage_dir / self.session_id
        self.messages: List[Message] = []
        self.tool_calls: List[Dict[str, Any]] = []
        self.start_time = time.time()
        self.end_time: Optional[float] = None

        # 创建存储目录
        self.storage_path.mkdir(parents=True, exist_ok=True)

        logger.info(f"✅ Session initialized: {self.session_id}")

    def add_message(self, message: Message) -> None:
        """添加消息"""
        self.messages.append(message)
        logger.debug(f"📝 Added message to session: {message.type}")

    def add_tool_call(
        self,
        tool_name: str,
        input_data: Dict[str, Any],
        result: Optional[Dict[str, Any]] = None
    ) -> None:
        """添加工具调用"""
        tool_call = {
            "id": len(self.tool_calls),
            "tool_name": tool_name,
            "input": input_data,
            "result": result,
            "timestamp": time.time()
        }
        self.tool_calls.append(tool_call)
        logger.debug(f"🔧 Added tool call to session: {tool_name}")

    def complete(self) -> None:
        """完成会话"""
        self.end_time = time.time()

    def get_duration_seconds(self) -> float:
        """获取会话时长（秒）"""
        if self.end_time:
            return self.end_time - self.start_time
        return time.time() - self.start_time

    def get_message_count(self) -> int:
        """获取消息数量"""
        return len(self.messages)

    def get_tool_call_count(self) -> int:
        """获取工具调用数量"""
        return len(self.tool_calls)

    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            "session_id": self.session_id,
            "duration_seconds": self.get_duration_seconds(),
            "message_count": self.get_message_count(),
            "tool_call_count": self.get_tool_call_count(),
            "start_time": self.start_time,
            "end_time": self.end_time,
            "tools_used": list(set(
                tc["tool_name"] for tc in self.tool_calls
            ))
        }

    def save_to_file(self, filename: str = "session.json") -> None:
        """保存会话到文件"""
        session_data = {
            "session_id": self.session_id,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "messages": [
                {
                    "type": msg.type,
                    "content": msg.content,
                    "metadata": msg.metadata
                }
                for msg in self.messages
            ],
            "tool_calls": self.tool_calls
        }

        file_path = self.storage_path / filename
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(session_data, f, indent=2, ensure_ascii=False)
            logger.info(f"💾 Session saved to: {file_path}")
        except Exception as e:
            logger.error(f"❌ Failed to save session: {e}")

    def load_from_file(self, filename: str = "session.json") -> bool:
        """从文件加载会话"""
        file_path = self.storage_path / filename
        if not file_path.exists():
            return False

        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            self.session_id = data.get("session_id", self.session_id)
            self.start_time = data.get("start_time", time.time())
            self.end_time = data.get("end_time")

            # 加载消息
            self.messages = []
            for msg_data in data.get("messages", []):
                self.messages.append(Message(
                    type=msg_data["type"],
                    content=msg_data["content"],
                    metadata=msg_data.get("metadata")
                ))

            # 加载工具调用
            self.tool_calls = data.get("tool_calls", [])

            logger.info(f"📂 Session loaded from: {file_path}")
            return True

        except Exception as e:
            logger.error(f"❌ Failed to load session: {e}")
            return False

    def export_as_memory(self) -> List[Memory]:
        """导出为记忆格式"""
        memories = []

        # 从消息创建记忆
        for msg in self.messages:
            if isinstance(msg.content, str):
                # 根据消息类型创建不同类型的记忆
                if msg.type == "user":
                    memory_type = MemoryType.USER_SCOPE
                elif msg.type == "assistant":
                    memory_type = MemoryType.PROJECT_SCOPE
                else:
                    memory_type = MemoryType.LOCAL_SCOPE

                memories.append(Memory(
                    id=self._generate_id(msg.content),
                    type=memory_type,
                    content=msg.content,
                    confidence=0.8,
                    timestamp=time.time()
                ))

        # 从工具调用创建记忆
        for tc in self.tool_calls:
            content = f"Tool: {tc['tool_name']}"
            if tc.get("input"):
                content += f" Input: {str(tc['input'])[:100]}"

            memories.append(Memory(
                id=self._generate_id(content),
                type=MemoryType.PROJECT_SCOPE,
                content=content,
                confidence=0.7,
                timestamp=time.time()
            ))

        return memories

    def filter_messages_by_type(
        self,
        message_types: List[str]
    ) -> List[Message]:
        """按消息类型过滤"""
        return [
            msg for msg in self.messages
            if msg.type in message_types
        ]

    def get_recent_messages(self, count: int = 10) -> List[Message]:
        """获取最近的N条消息"""
        return self.messages[-count:] if self.messages else []

    def get_messages_by_tool_calls(self, tool_names: List[str]) -> List[Message]:
        """获取与指定工具调用相关的消息"""
        related_messages = []

        for tc in self.tool_calls:
            if tc["tool_name"] in tool_names:
                # 查找该工具调用前后的消息
                tool_call_idx = self.tool_calls.index(tc)
                start_idx = max(0, tool_call_idx - 5)
                end_idx = min(len(self.messages), tool_call_idx + 5)

                related_messages.extend(self.messages[start_idx:end_idx])

        return related_messages

    def _generate_id(self, content: str) -> str:
        """生成ID"""
        import hashlib
        return hashlib.md5(content.encode()).hexdigest()[:16]
