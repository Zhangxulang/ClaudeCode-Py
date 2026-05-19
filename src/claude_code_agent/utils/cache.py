"""Cache Utils"""
import time
from typing import Any, Optional, Callable, TypeVar, Dict, List
from functools import wraps

T = TypeVar("T")


class CacheKey:
    """缓存键"""

    def __init__(self, key: str, **kwargs):
        self.key = key
        self.params = kwargs

    def __str__(self) -> str:
        """转换为字符串"""
        params_str = ",".join(f"{k}={v}" for k, v in sorted(self.params.items()))
        return f"{self.key}({params_str})"

    def __hash__(self) -> int:
        """哈希"""
        return hash(str(self))

    def __eq__(self, other: Any) -> bool:
        """相等"""
        if not isinstance(other, CacheKey):
            return False
        return self.key == other.key and self.params == other.params

    @classmethod
    def from_callable(cls, func: Callable, *args, **kwargs) -> "CacheKey":
        """从函数和参数创建键"""
        func_name = func.__name__
        params = {**kwargs}

        # 添加位置参数
        for i, arg in enumerate(args):
            params[f"arg{i}"] = str(arg)

        return cls(func_name, **params)


class Cache:
    """缓存类"""

    def __init__(self, max_size: int = 100, ttl: int = 3600):
        self._cache: Dict[CacheKey, Any] = {}
        self._max_size = max_size
        self._ttl = ttl  # 默认 1 小时
        self._hits = 0
        self._misses = 0

    def get(self, key: CacheKey) -> Optional[Any]:
        """获取缓存值"""
        if key not in self._cache:
            self._misses += 1
            return None

        cached = self._cache[key]

        # 检查是否过期
        if time.time() - cached["timestamp"] > self._ttl:
            del self._cache[key]
            self._misses += 1
            return None

        self._hits += 1
        return cached["value"]

    def set(self, key: CacheKey, value: T, ttl: Optional[int] = None) -> None:
        """设置缓存值"""
        # 检查缓存大小
        if len(self._cache) >= self._max_size:
            self._evict_oldest()

        ttl = ttl or self._ttl
        self._cache[key] = {
            "value": value,
            "timestamp": time.time(),
            "ttl": ttl
        }

    def delete(self, key: CacheKey) -> bool:
        """删除缓存值"""
        if key in self._cache:
            del self._cache[key]
            return True
        return False

    def clear(self) -> None:
        """清除所有缓存"""
        self._cache.clear()

    def _evict_oldest(self) -> None:
        """移除最旧的缓存项"""
        if not self._cache:
            return

        # 移除最早添加的项
        oldest_key = min(
            self._cache.keys(),
            key=lambda k: self._cache[k]["timestamp"]
        )
        del self._cache[oldest_key]

    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        total = self._hits + self._misses
        hit_rate = (self._hits / total * 100) if total > 0 else 0

        return {
            "hits": self._hits,
            "misses": self._misses,
            "hit_rate": f"{hit_rate:.2f}%",
            "size": len(self._cache),
            "max_size": self._max_size
        }

    def is_empty(self) -> bool:
        """检查是否为空"""
        return len(self._cache) == 0

    def has_key(self, key: CacheKey) -> bool:
        """检查是否有指定键"""
        if key not in self._cache:
            return False

        # 检查是否过期
        cached = self._cache[key]
        return time.time() - cached["timestamp"] <= self._ttl


def cached(
    cache: Optional[Cache] = None,
    ttl: int = 3600,
    key_factory: Optional[Callable] = None
) -> Callable:
    """缓存装饰器"""

    def decorator(func: Callable) -> Callable:
        cache = cache or Cache(ttl=ttl)

        @wraps(func)
        def wrapper(*args, **kwargs):
            # 创建缓存键
            key = key_factory.from_callable(func, *args, **kwargs) if key_factory else CacheKey.from_callable(func, *args, **kwargs)

            # 尝试从缓存获取
            cached_value = cache.get(key)
            if cached_value is not None:
                return cached_value

            # 执行函数
            result = func(*args, **kwargs)

            # 存储到缓存
            cache.set(key, result, ttl)

            return result

        return wrapper

    return decorator


class MultiLevelCache:
    """多级缓存"""

    def __init__(
        self,
        *caches: Cache,
        default_ttl: int = 3600
    ):
        self._caches = list(caches)
        self._default_ttl = default_ttl

    def get(self, key: CacheKey) -> Optional[Any]:
        """获取缓存值（从最内层到最外层）"""
        for cache in reversed(self._caches):
            value = cache.get(key)
            if value is not None:
                return value
        return None

    def set(self, key: CacheKey, value: T, ttl: Optional[int] = None) -> None:
        """设置缓存值（设置到所有缓存）"""
        ttl = ttl or self._default_ttl
        for cache in self._caches:
            cache.set(key, value, ttl)

    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        stats = {}

        for i, cache in enumerate(self._caches, 1):
            stats[f"cache_{i}"] = cache.get_stats()

        return stats
