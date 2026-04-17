"""通用装饰器.

提供错误处理、重试、日志记录等通用装饰器。
"""

from __future__ import annotations

import functools
import time
from typing import Any, Callable, TypeVar, ParamSpec

from ..utils.Logger import get_logger
from ..utils.interval import sleep_interval

logger = get_logger(__name__)

P = ParamSpec("P")
R = TypeVar("R")


def handle_errors(
    default_return: Any = None,
    log_error: bool = True,
    reraise: bool = False,
):
    """
    错误处理装饰器.
    
    Args:
        default_return: 发生错误时的默认返回值
        log_error: 是否记录错误日志
        reraise: 是否重新抛出异常
    
    Returns:
        装饰器函数
    """
    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        @functools.wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            try:
                return func(*args, **kwargs)
            except Exception as e:
                if log_error:
                    logger.error(
                        f"函数 {func.__name__} 执行失败: {str(e)}",
                        exc_info=True,
                    )
                if reraise:
                    raise
                return default_return
        return wrapper
    return decorator


def retry_on_failure(
    max_retries: int = 3,
    delay: float = 1.0,
    backoff: float = 2.0,
    exceptions: tuple[type[Exception], ...] = (Exception,),
):
    """
    重试装饰器.
    
    Args:
        max_retries: 最大重试次数
        delay: 初始延迟时间（秒）
        backoff: 退避倍数
        exceptions: 需要重试的异常类型
    
    Returns:
        装饰器函数
    """
    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        @functools.wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            last_exception = None
            current_delay = delay
            
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt < max_retries:
                        logger.warning(
                            f"函数 {func.__name__} 执行失败 (尝试 {attempt + 1}/{max_retries + 1}): {str(e)}，"
                            f"{current_delay:.2f}秒后重试"
                        )
                        sleep_interval(current_delay, variance=0.0)
                        current_delay *= backoff
                    else:
                        logger.error(
                            f"函数 {func.__name__} 重试 {max_retries} 次后仍然失败: {str(e)}"
                        )
            
            raise last_exception
        return wrapper
    return decorator


def log_execution_time(func: Callable[P, R]) -> Callable[P, R]:
    """
    记录执行时间装饰器.
    
    Returns:
        装饰器函数
    """
    @functools.wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        start_time = time.time()
        try:
            result = func(*args, **kwargs)
            elapsed = time.time() - start_time
            logger.debug(f"函数 {func.__name__} 执行耗时: {elapsed:.2f}秒")
            return result
        except Exception as e:
            elapsed = time.time() - start_time
            logger.error(
                f"函数 {func.__name__} 执行失败 (耗时: {elapsed:.2f}秒): {str(e)}"
            )
            raise
    return wrapper


def validate_input(**validators: Callable[[Any], bool]):
    """
    输入验证装饰器.
    
    Args:
        **validators: 参数名到验证函数的映射
    
    Returns:
        装饰器函数
    """
    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        @functools.wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            # 获取函数签名
            import inspect
            sig = inspect.signature(func)
            bound_args = sig.bind(*args, **kwargs)
            bound_args.apply_defaults()
            
            # 验证参数
            for param_name, validator in validators.items():
                if param_name in bound_args.arguments:
                    value = bound_args.arguments[param_name]
                    if not validator(value):
                        raise ValueError(f"参数 {param_name} 验证失败: {value}")
            
            return func(*args, **kwargs)
        return wrapper
    return decorator


__all__ = [
    "handle_errors",
    "retry_on_failure",
    "log_execution_time",
    "validate_input",
]

