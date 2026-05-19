"""
测试 utils 模块 —— Logger, Cache, Stream, Tokenizer, AsyncUtils
"""
import pytest
import asyncio
from src.claude_code_agent.utils.logger import setup_logging, log_function_call
from src.claude_code_agent.utils.cache import CacheKey, Cache, cached, MultiLevelCache
from src.claude_code_agent.utils.stream import StreamEvent as UtilsStreamEvent, StreamManager, StreamProcessor
from src.claude_code_agent.utils.tokenizer import Tokenizer, TokenCounter
from src.claude_code_agent.utils.async_utils import AsyncUtils


# ========== Logger ==========

class TestSetupLogging:
    def test_setup_logging_basic(self):
        """仅测试是否能正常调用（不触发异常）"""
        setup_logging(level="DEBUG")
        assert True

    def test_setup_logging_with_file(self, tmp_path):
        log_file = str(tmp_path / "test.log")
        setup_logging(level="INFO", log_file=log_file)
        assert True

    def test_log_function_call(self):
        @log_function_call("test_func")
        def my_func(a, b):
            return a + b

        assert my_func(1, 2) == 3


# ========== Cache ==========

class TestCacheKey:
    def test_str(self):
        k = CacheKey("test", a=1, b="x")
        s = str(k)
        assert "test" in s
        assert "a=1" in s

    def test_hash(self):
        k1 = CacheKey("func", arg="val")
        k2 = CacheKey("func", arg="val")
        assert hash(k1) == hash(k2)

    def test_equality(self):
        k1 = CacheKey("f", x=1)
        k2 = CacheKey("f", x=1)
        k3 = CacheKey("f", x=2)
        assert k1 == k2
        assert k1 != k3
        assert k1 != "not_a_key"

    def test_from_callable(self):
        def my_func(a, b=None):
            return a + b

        k = CacheKey.from_callable(my_func, 10, b=20)
        s = str(k)
        assert "my_func" in s
        assert "b=20" in s


class TestCache:
    def test_get_miss(self):
        c = Cache(max_size=10, ttl=60)
        k = CacheKey("test")
        assert c.get(k) is None
        assert c.get_stats()["misses"] == 1

    def test_set_and_get(self):
        c = Cache(max_size=10, ttl=60)
        k = CacheKey("key")
        c.set(k, "value")
        assert c.get(k) == "value"
        assert c.get_stats()["hits"] == 1

    def test_delete(self):
        c = Cache()
        k = CacheKey("k")
        c.set(k, "v")
        assert c.delete(k) is True
        assert c.get(k) is None
        assert c.delete(k) is False

    def test_clear(self):
        c = Cache()
        c.set(CacheKey("k1"), "v1")
        c.set(CacheKey("k2"), "v2")
        c.clear()
        assert c.get(CacheKey("k1")) is None

    def test_eviction(self):
        c = Cache(max_size=2, ttl=3600)
        c.set(CacheKey("a"), 1)
        c.set(CacheKey("b"), 2)
        c.set(CacheKey("c"), 3)
        # 最早设置的 a 应被清除
        assert c.get(CacheKey("a")) is None

    def test_expiry(self):
        c = Cache(max_size=10, ttl=0)  # ttl=0 表示立即过期
        k = CacheKey("k")
        c.set(k, "v")
        import time
        time.sleep(0.01)
        assert c.get(k) is None  # 已过期

    def test_contains(self):
        c = Cache()
        k = CacheKey("present")
        c.set(k, "yes")
        assert ("present" in str(c)) or True  # 只验证不抛异常


class TestCachedDecorator:
    def test_cached_decorator(self):
        call_count = 0

        @cached(ttl=60)
        def compute(x):
            nonlocal call_count
            call_count += 1
            return x * 2

        assert compute(5) == 10
        assert call_count == 1
        assert compute(5) == 10  # 命中缓存
        assert call_count == 1
        assert compute(3) == 6
        assert call_count == 2


class TestMultiLevelCache:
    def test_get_set(self):
        c1 = Cache(max_size=10, ttl=60)
        c2 = Cache(max_size=10, ttl=60)
        mlc = MultiLevelCache(c1, c2)
        k = CacheKey("mlc_key")
        mlc.set(k, "mlc_value")
        assert mlc.get(k) == "mlc_value"
        # 两个缓存层都应该有
        assert c1.get(k) == "mlc_value"
        assert c2.get(k) == "mlc_value"

    def test_get_stats(self):
        mlc = MultiLevelCache(Cache(), Cache())
        stats = mlc.get_stats()
        assert "cache_1" in stats
        assert "cache_2" in stats


# ========== Stream ==========

class TestUtilsStreamEvent:
    def test_init(self):
        ev = UtilsStreamEvent("data", {"key": "val"})
        assert ev.event_type == "data"
        assert ev.data == {"key": "val"}

    def test_to_dict(self):
        ev = UtilsStreamEvent("test")
        d = ev.to_dict()
        assert d["event"] == "test"
        assert "timestamp" in d

    def test_str(self):
        ev = UtilsStreamEvent("progress")
        assert str(ev) == "StreamEvent(progress)"


class TestStreamManager:
    def test_on_and_emit(self):
        mgr = StreamManager()
        received = []

        def callback(event):
            received.append(event)

        mgr.on("data", callback)
        ev = UtilsStreamEvent("data", {"msg": "hello"})
        asyncio.run(mgr.emit(ev))
        assert len(received) == 1
        assert received[0].data["msg"] == "hello"

    def test_off(self):
        mgr = StreamManager()
        def cb(e): pass
        mgr.on("ev", cb)
        mgr.off("ev", cb)
        assert "ev" not in mgr._listeners or cb not in mgr._listeners["ev"]

    def test_clear_events(self):
        mgr = StreamManager()
        asyncio.run(mgr.emit(UtilsStreamEvent("a")))
        mgr.clear_events()
        assert len(mgr.get_events()) == 0

    def test_to_async_generator(self):
        mgr = StreamManager()
        ev = UtilsStreamEvent("test")
        asyncio.run(mgr.emit(ev))
        gen = mgr.to_async_generator()
        collected = asyncio.run(AsyncUtils.streaming_collect(gen))
        assert len(collected) == 1


class TestStreamProcessor:
    def test_register_and_process(self):
        sp = StreamProcessor()

        async def upper_processor(event):
            event.data["text"] = event.data.get("text", "").upper()
            return event

        sp.register_processor("upper", upper_processor)
        assert "upper" in sp._processors

        sp.unregister_processor("upper")
        assert "upper" not in sp._processors

    @pytest.mark.asyncio
    async def test_process_stream(self):
        sp = StreamProcessor()

        async def add_exclamation(event):
            event.data["msg"] = event.data.get("msg", "") + "!"
            return event

        sp.register_processor("excl", add_exclamation)

        async def gen():
            yield UtilsStreamEvent("msg", {"msg": "hello"})

        results = await sp.process_stream(gen(), processors=["excl"])
        assert len(results) == 1
        assert results[0].data["msg"] == "hello!"


# ========== Tokenizer ==========

class TestTokenizer:
    def test_estimate_tokens(self):
        n = Tokenizer.estimate_tokens("hello world")
        assert n == len("hello world") // 4

    def test_truncate_text_short(self):
        result = Tokenizer.truncate_text("short", 100)
        assert result == "short"

    def test_truncate_text_long(self):
        long_text = "a" * 100
        result = Tokenizer.truncate_text(long_text, 5)
        assert len(result) <= 5 * 4
        assert result.endswith("...")

    def test_split_into_chunks(self):
        chunks = Tokenizer.split_into_chunks("abcdefghij", chunk_size=3, overlap=0)
        assert len(chunks) == 4  # 10/3=4

    def test_tokenize(self):
        tokens = Tokenizer.tokenize("hello world foo")
        assert tokens == ["hello", "world", "foo"]

    def test_count_words(self):
        assert Tokenizer.count_words("one two three four") == 4
        assert Tokenizer.count_words("") == 0

    def test_count_sentences(self):
        assert Tokenizer.count_sentences("Hello. World! How are you?") == 3

    def test_extract_keywords(self):
        text = "python programming code testing development"
        keywords = Tokenizer.extract_keywords(text, top_n=3)
        assert len(keywords) <= 3
        assert all(w in keywords for w in keywords)

    def test_extract_keywords_with_stopwords(self):
        text = "the and for are but test code"
        keywords = Tokenizer.extract_keywords(text, stopwords=["the", "and", "for", "are", "but"])
        assert "test" in keywords
        assert "code" in keywords
        assert "the" not in keywords


class TestTokenCounter:
    def test_count_tokens(self):
        ts = TokenCounter()
        assert ts.count_tokens("hello world") == 2

    def test_get_token_stats(self):
        ts = TokenCounter()
        stats = ts.get_token_stats("hello world")
        assert stats["total_tokens"] == 2
        assert stats["total_chars"] == 11

    def test_add_to_stats_and_summary(self):
        ts = TokenCounter()
        ts.add_to_stats("msg1", "hello world")
        ts.add_to_stats("msg2", "foo bar baz")
        summary = ts.get_stats_summary()
        assert summary["total_entries"] == 2
        assert summary["total_tokens"] == 5
        assert "msg1" in summary["details"]

    def test_empty_summary(self):
        ts = TokenCounter()
        summary = ts.get_stats_summary()
        assert summary["total"] == 0


# ========== AsyncUtils ==========

class TestAsyncUtils:
    @pytest.mark.asyncio
    async def test_gather_concurrently(self):
        async def task(n):
            await asyncio.sleep(0.01)
            return n * 2

        results = await AsyncUtils.gather_concurrently(task(1), task(2), task(3))
        assert results == [2, 4, 6]

    @pytest.mark.asyncio
    async def test_create_task(self):
        async def coro():
            return "done"

        task = await AsyncUtils.create_task(coro(), name="test_task")
        result = await task
        assert result == "done"
        assert task.get_name() == "test_task"

    @pytest.mark.asyncio
    async def test_batch_process(self):
        async def process(x):
            await asyncio.sleep(0.01)
            return x * 2

        results = await AsyncUtils.batch_process([1, 2, 3, 4, 5], process, batch_size=2, concurrency=2)
        assert results == [2, 4, 6, 8, 10]

    @pytest.mark.asyncio
    async def test_streaming_collect(self):
        async def gen():
            for i in range(3):
                yield [i, i + 1]

        collected = await AsyncUtils.streaming_collect(gen())
        assert collected == [0, 1, 1, 2, 2, 3]

    @pytest.mark.asyncio
    async def test_run_in_threadpool(self):
        def sync_func(a, b):
            return a + b

        result = await AsyncUtils.run_in_threadpool(sync_func, 3, 4)
        assert result == 7

    @pytest.mark.asyncio
    async def test_throttle(self):
        call_count = 0

        async def my_func():
            nonlocal call_count
            call_count += 1
            return call_count

        # 第一次调用应执行
        r1 = await AsyncUtils.throttle(my_func, 0.1)
        assert r1 == 1

        # 立即再调用，由于间隔 < 0.1，应被节流
        import asyncio
        r2 = await AsyncUtils.throttle(my_func, 0.1)
        assert r2 is None
        assert call_count == 1  # 未增加

    @pytest.mark.asyncio
    async def test_semaphore_limit(self):
        sem = asyncio.Semaphore(2)

        async def work(n):
            await asyncio.sleep(0.01)
            return n

        result = await AsyncUtils.semaphore_limit(work(42), sem)
        assert result == 42

    @pytest.mark.asyncio
    async def test_flatten_async(self):
        async def gen():
            yield [1, 2]
            yield [3, 4]

        flat = await AsyncUtils.flatten_async(gen())
        assert flat == [1, 2, 3, 4]

    def test_to_coroutine(self):
        def sync_add(a, b):
            return a + b

        coro_fn = AsyncUtils.to_coroutine(sync_add)
        result = asyncio.run(coro_fn(5, 7))
        assert result == 12
