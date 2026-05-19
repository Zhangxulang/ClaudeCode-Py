"""Agent State"""
from dataclasses import dataclass, field
from typing import Dict, Any, Optional, List
from enum import Enum
import time


class AgentStatus(str, Enum):
    """Agent 状态"""
    INITIALIZED = "initialized"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    PAUSED = "paused"
    STOPPED = "stopped"


@dataclass
class AgentState:
    """Agent 状态"""
    agent_id: str = field(default_factory=lambda: f"agent_{int(time.time())}")
    status: AgentStatus = AgentStatus.INITIALIZED
    current_step: int = 0
    total_steps: int = 0
    iteration: int = 0
    max_iterations: int = 10

    # 执行上下文
    user_prompt: Optional[str] = None
    response: Optional[str] = None
    tool_calls: int = 0
    tool_results: int = 0
    messages: List[str] = field(default_factory=list)

    # 计时
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    elapsed_seconds: float = 0.0

    # 元数据
    metadata: Dict[str, Any] = field(default_factory=dict)

    # 进度
    progress_percentage: float = 0.0
    current_message: Optional[str] = None

    # 错误信息
    error: Optional[str] = None
    error_type: Optional[str] = None

    def __post_init__(self) -> None:
        """初始化后处理"""
        if isinstance(self.status, str):
            try:
                self.status = AgentStatus(self.status.lower())
            except ValueError:
                self.status = AgentStatus.INITIALIZED

    def start(self) -> None:
        """开始执行"""
        self.status = AgentStatus.RUNNING
        self.start_time = time.time()
        logger.info(f"🚀 Agent {self.agent_id} started")

    def complete(self) -> None:
        """完成执行"""
        self.status = AgentStatus.COMPLETED
        self.end_time = time.time()
        self.elapsed_seconds = self.end_time - self.start_time
        logger.info(f"✅ Agent {self.agent_id} completed in {self.elapsed_seconds:.2f}s")

    def fail(self, error: str, error_type: Optional[str] = None) -> None:
        """失败"""
        self.status = AgentStatus.FAILED
        self.error = error
        self.error_type = error_type
        self.end_time = time.time()
        self.elapsed_seconds = self.end_time - self.start_time
        logger.error(f"❌ Agent {self.agent_id} failed: {error}")

    def pause(self) -> None:
        """暂停"""
        if self.status == AgentStatus.RUNNING:
            self.status = AgentStatus.PAUSED
            logger.info(f"⏸️  Agent {self.agent_id} paused")

    def resume(self) -> None:
        """恢复"""
        if self.status == AgentStatus.PAUSED:
            self.status = AgentStatus.RUNNING
            self.start_time = time.time()
            logger.info(f"▶️  Agent {self.agent_id} resumed")

    def stop(self) -> None:
        """停止"""
        self.status = AgentStatus.STOPPED
        self.end_time = time.time()
        self.elapsed_seconds = self.end_time - self.start_time
        logger.info(f"⏹️  Agent {self.agent_id} stopped")

    def increment_step(self) -> None:
        """增加步骤"""
        self.current_step += 1
        self.progress_percentage = min(100.0, (self.current_step / self.total_steps) * 100)
        logger.debug(f"📊 Step {self.current_step}/{self.total_steps}: {self.progress_percentage:.1f}%")

    def set_message(self, message: str) -> None:
        """设置当前消息"""
        self.current_message = message

    def add_message(self, message: str) -> None:
        """添加消息"""
        self.messages.append(message)

    def get_duration(self) -> float:
        """获取执行时长"""
        if self.start_time and self.end_time:
            return self.end_time - self.start_time
        elif self.start_time:
            return time.time() - self.start_time
        return 0.0

    def get_progress(self) -> Dict[str, Any]:
        """获取进度信息"""
        return {
            "agent_id": self.agent_id,
            "status": self.status.value,
            "current_step": self.current_step,
            "total_steps": self.total_steps,
            "progress_percentage": self.progress_percentage,
            "elapsed_seconds": self.get_duration(),
            "messages_count": len(self.messages),
            "tool_calls": self.tool_calls,
            "tool_results": self.tool_results
        }

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "agent_id": self.agent_id,
            "status": self.status.value,
            "current_step": self.current_step,
            "total_steps": self.total_steps,
            "iteration": self.iteration,
            "max_iterations": self.max_iterations,
            "user_prompt": self.user_prompt,
            "response": self.response,
            "tool_calls": self.tool_calls,
            "tool_results": self.tool_results,
            "elapsed_seconds": self.get_duration(),
            "metadata": self.metadata,
            "progress_percentage": self.progress_percentage,
            "current_message": self.current_message,
            "error": self.error,
            "error_type": self.error_type
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AgentState":
        """从字典创建"""
        return cls(
            agent_id=data.get("agent_id"),
            status=data.get("status"),
            current_step=data.get("current_step", 0),
            total_steps=data.get("total_steps", 0),
            iteration=data.get("iteration", 0),
            max_iterations=data.get("max_iterations", 10),
            user_prompt=data.get("user_prompt"),
            response=data.get("response"),
            tool_calls=data.get("tool_calls", 0),
            tool_results=data.get("tool_results", 0),
            metadata=data.get("metadata", {}),
            progress_percentage=data.get("progress_percentage", 0.0),
            current_message=data.get("current_message"),
            error=data.get("error"),
            error_type=data.get("error_type")
        )


from loguru import logger
