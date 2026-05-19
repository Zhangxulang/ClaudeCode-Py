"""Stream Utils"""
from typing import Any, Dict, Optional, AsyncGenerator, List


class StreamEvent:
    """流事件"""

    def __init__(
        self,
        event_type: str,
        data: Optional[Dict[str, Any]] = None
    ):
        self.event_type = event_type
        self.data = data or {}
        self.timestamp: float = self._get_current_time()

    def _get_current_time(self) -> float:
        """获取当前时间"""
        import asyncio
        return asyncio.get_event_loop().time()

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "event": self.event_type,
            "data": self.data,
            "timestamp": self.timestamp
        }

    def __str__(self) -> str:
        """字符串表示"""
        return f"StreamEvent({self.event_type})"


class StreamManager:
    """流管理器"""

    def __init__(self):
        self._listeners: Dict[str, List[callable]] = {}
        self._current_events: List[StreamEvent] = []
        self._is_running = False

    def on(self, event_type: str, callback: callable) -> None:
        """注册事件监听器"""
        if event_type not in self._listeners:
            self._listeners[event_type] = []

        self._listeners[event_type].append(callback)

    def off(self, event_type: str, callback: callable) -> None:
        """移除事件监听器"""
        if event_type in self._listeners and callback in self._listeners[event_type]:
            self._listeners[event_type].remove(callback)

    async def emit(self, event: StreamEvent) -> None:
        """发送事件"""
        self._current_events.append(event)

        # 通知所有监听器
        if event.event_type in self._listeners:
            for callback in self._listeners[event_type]:
                try:
                    if hasattr(callback, '__anext__'):
                        # 协程函数
                        await callback(event)
                    else:
                        callback(event)
                except Exception as e:
                    print(f"Error in event listener: {e}")

    async def emit_many(self, events: List[StreamEvent]) -> None:
        """发送多个事件"""
        for event in events:
            await self.emit(event)

    async def to_async_generator(self) -> AsyncGenerator[StreamEvent, None]:
        """转换为异步生成器"""
        for event in self._current_events:
            yield event

    def clear_events(self) -> None:
        """清除所有事件"""
        self._current_events.clear()

    def get_events(self) -> List[StreamEvent]:
        """获取所有事件"""
        return self._current_events.copy()

    def get_events_by_type(self, event_type: str) -> List[StreamEvent]:
        """获取指定类型的事件"""
        return [e for e in self._current_events if e.event_type == event_type]

    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            "total_events": len(self._current_events),
            "events_by_type": {
                event_type: len(self.get_events_by_type(event_type))
                for event_type in set(e.event_type for e in self._current_events)
            }
        }


class StreamWriter:
    """流写入器"""

    def __init__(
        self,
        output: str,
        mode: str = "a"
    ):
        self.output = output
        self.mode = mode
        self._file = None

    async def __aenter__(self):
        """异步上下文管理器"""
        import aiofiles
        self._file = await aiofiles.open(self.output, self.mode, encoding='utf-8')
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """异步上下文管理器退出"""
        if self._file:
            await self._file.close()

    async def write(self, data: str) -> None:
        """写入数据"""
        if self._file:
            await self._file.write(data + "\n")

    async def flush(self) -> None:
        """刷新"""
        if self._file:
            await self._file.flush()


class StreamReader:
    """流读取器"""

    def __init__(self, input_file: str):
        self.input_file = input_file

    async def read_lines(self) -> AsyncGenerator[str, None]:
        """逐行读取"""
        import aiofiles
        async with aiofiles.open(self.input_file, 'r', encoding='utf-8') as f:
            async for line in f:
                yield line.strip()


class StreamProcessor:
    """流处理器"""

    def __init__(self):
        self._processors: Dict[str, callable] = {}

    def register_processor(self, processor_name: str, processor: callable) -> None:
        """注册处理器"""
        self._processors[processor_name] = processor

    def unregister_processor(self, processor_name: str) -> None:
        """移除处理器"""
        if processor_name in self._processors:
            del self._processors[processor_name]

    async def process_stream(
        self,
        events: AsyncGenerator[StreamEvent, None],
        processors: Optional[List[str]] = None
    ) -> List[StreamEvent]:
        """处理流"""
        processed_events = []

        async for event in events:
            # 应用所有处理器
            if processors:
                for processor_name in processors:
                    if processor_name in self._processors:
                        processed = await self._processors[processor_name](event)
                        if processed:
                            event = processed

            processed_events.append(event)

        return processed_events
