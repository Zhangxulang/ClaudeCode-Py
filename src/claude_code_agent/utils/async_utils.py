"""Async Utils"""
import asyncio
import inspect
from typing import Any, Callable, Awaitable, TypeVar, List, Optional, AsyncGenerator


T = TypeVar("T")


class AsyncUtils:
    """Async 工具类"""

    @staticmethod
    async def run_in_threadpool(
        func: Callable[..., T],
        *args,
        **kwargs
    ) -> T:
        """在线程池中运行同步函数"""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, func, *args, **kwargs)

    @staticmethod
    async def gather_concurrently(
        *tasks: Awaitable[T],
        return_exceptions: bool = False
    ) -> List[Any]:
        """并发执行多个异步任务"""
        return await asyncio.gather(*tasks, return_exceptions=return_exceptions)

    @staticmethod
    async def create_task(
        coro: Awaitable[T],
        name: Optional[str] = None
    ) -> asyncio.Task[T]:
        """创建任务"""
        task = asyncio.create_task(coro)
        if name:
            task.set_name(name)
        return task

    @staticmethod
    async def wait_all(
        *tasks: asyncio.Task,
        timeout: Optional[float] = None
    ) -> List[Any]:
        """等待所有任务完成"""
        if timeout:
            return await asyncio.wait(*tasks, timeout=timeout)
        return await asyncio.gather(*tasks)

    @staticmethod
    async def wait_any(
        *tasks: asyncio.Task,
        timeout: Optional[float] = None
    ) -> tuple[asyncio.Task, Any]:
        """等待任意任务完成"""
        done, pending = await asyncio.wait(
            *tasks,
            return_when=asyncio.FIRST_COMPLETED,
            timeout=timeout
        )

        if done:
            task = done.pop()
            try:
                result = await task
            except Exception:
                result = None
            return task, result

        return None, None

    @staticmethod
    async def batch_process(
        items: List[T],
        process_fn: Callable[[T], Awaitable[Any]],
        batch_size: int = 10,
        concurrency: int = 10
    ) -> List[Any]:
        """批量处理"""
        results = []

        # 分批处理
        for i in range(0, len(items), batch_size):
            batch = items[i:i + batch_size]

            # 并发处理批次
            batch_results = await asyncio.gather(
                *[process_fn(item) for item in batch],
                return_exceptions=True
            )

            results.extend(batch_results)

        return results

    @staticmethod
    async def streaming_collect(
        async_generator: AsyncGenerator[T, None],
        chunk_size: int = 1
    ) -> List[T]:
        """从异步生成器中收集所有项"""
        collected = []

        async for chunk in async_generator:
            collected.extend(chunk)

        return collected

    @staticmethod
    def to_coroutine(
        func: Callable[..., T]
    ) -> Callable[..., Awaitable[T]]:
        """将同步函数转换为协程函数"""
        async def wrapper(*args, **kwargs):
            return func(*args, **kwargs)

        return wrapper

    @staticmethod
    def is_async_function(
        func: Callable
    ) -> bool:
        """检查是否是异步函数"""
        return inspect.iscoroutinefunction(func)

    @staticmethod
    async def retry_async(
        func: Callable[..., Awaitable[T]],
        max_retries: int = 3,
        delay: float = 1.0,
        backoff: float = 2.0,
        *args,
        **kwargs
    ) -> T:
        """重试异步函数"""
        import time

        last_exception = None

        for attempt in range(max_retries):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                last_exception = e
                if attempt < max_retries - 1:
                    wait_time = delay * (backoff ** attempt)
                    await asyncio.sleep(wait_time)

        raise last_exception

    @staticmethod
    async def timeout_async(
        coro: Awaitable[T],
        timeout: float
    ) -> T:
        """设置异步操作超时"""
        try:
            return await asyncio.wait_for(coro, timeout=timeout)
        except asyncio.TimeoutError:
            raise TimeoutError(f"Async operation timed out after {timeout}s")

    @staticmethod
    async def cancel_after_delay(
        task: asyncio.Task,
        delay: float
    ) -> None:
        """延迟取消任务"""
        async def delayed_cancel():
            await asyncio.sleep(delay)
            if not task.done():
                task.cancel()

        asyncio.create_task(delayed_cancel())

    @staticmethod
    async def debounce(
        func: Callable[..., Awaitable[T]],
        delay: float,
        *args,
        **kwargs
    ) -> T:
        """防抖函数"""
        if hasattr(debounce, "_timer"):
            debounce._timer.cancel()

        debounce._timer = asyncio.create_task(
            asyncio.sleep(delay)
        )
        await debounce._timer

        return await func(*args, **kwargs)

    @staticmethod
    async def throttle(
        func: Callable[..., Awaitable[T]],
        interval: float,
        *args,
        **kwargs
    ) -> T:
        """节流函数"""
        current_time = asyncio.get_event_loop().time()

        if not hasattr(throttle, "_last_call") or \
           (current_time - throttle._last_call) >= interval:

            throttle._last_call = current_time
            return await func(*args, **kwargs)

        return None

    @staticmethod
    async def semaphore_limit(
        coro: Awaitable[T],
        semaphore: asyncio.Semaphore
    ) -> T:
        """使用信号量限制并发"""
        async with semaphore:
            return await coro

    @staticmethod
    async def gather_with_semaphore(
        *tasks: Awaitable[T],
        semaphore: asyncio.Semaphore,
        return_exceptions: bool = False
    ) -> List[Any]:
        """使用信号量并发执行"""
        async def limited_task(task: Awaitable[T]):
            async with semaphore:
                return await task

        return await asyncio.gather(
            *[limited_task(t) for t in tasks],
            return_exceptions=return_exceptions
        )

    @staticmethod
    async def flatten_async(
        async_iterable: AsyncGenerator[Any, None]
    ) -> List[Any]:
        """扁平化异步生成器"""
        result = []

        async for item in async_iterable:
            if isinstance(item, (list, tuple, set)):
                result.extend(item)
            else:
                result.append(item)

        return result
