"""Logger Utils"""
import sys
from functools import wraps
from typing import Optional, Callable
from loguru import logger


def setup_logging(
    level: str = "INFO",
    format_str: Optional[str] = None,
    log_file: Optional[str] = None
) -> None:
    """配置日志系统"""
    # 移除默认处理器
    logger.remove()

    # 默认格式
    default_format = (
        "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
        "<level>{level: <8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
        "<level>{message}</level>"
    )

    format_str = format_str or default_format

    # 控制台输出
    logger.add(
        sys.stderr,
        level=level,
        format=format_str,
        colorize=True
    )

    # 文件输出（可选）
    if log_file:
        logger.add(
            log_file,
            level=level,
            format=default_format,
            rotation="10 MB",
            retention="10 days",
            compression="zip"
        )

    logger.info(f"✅ Logging configured at level: {level}")


def get_logger(name: str) -> logger:
    """获取指定名称的 logger"""
    return logger.bind(name=name)


def set_level(level: str) -> None:
    """设置日志级别"""
    logger.info(f"🪝 Setting log level to: {level}")
    logger.remove()
    logger.add(
        sys.stderr,
        level=level,
        colorize=True
    )


def log_function_call(name: str) -> Callable:
    """记录函数调用的装饰器"""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            logger.debug(f"🔧 Calling {name}({', '.join(map(str, args))}, {kwargs})")
            try:
                result = func(*args, **kwargs)
                logger.debug(f"✅ {name} completed")
                return result
            except Exception as e:
                logger.error(f"❌ {name} failed: {e}")
                raise
        return wrapper
    return decorator
