"""
Utility Decorators for Rate Limiting and Retry

提供两个装饰器：
1. rate_limit: 基于滑动时间窗口的请求限流
2. exponential_backoff: 指数退避重试装饰器
"""

import functools
import logging
import time
from collections import deque
from threading import Lock
from typing import Callable, Optional, TypeVar, Any

logger = logging.getLogger(__name__)

# 泛型返回类型
T = TypeVar("T")


class RateLimiter:
    """
    基于滑动时间窗口的请求限流器

    使用 deque 记录每次请求的时间戳，在每次请求前检查时间窗口内的请求数。
    """

    def __init__(self, max_requests: int = 60, window_seconds: float = 60.0):
        """
        初始化限流器

        Args:
            max_requests: 时间窗口内允许的最大请求数
            window_seconds: 时间窗口大小（秒）
        """
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests = deque()
        self.lock = Lock()

    def acquire(self) -> bool:
        """
        尝试获取请求许可

        Returns:
            True 表示允许请求，False 表示被限流
        """
        with self.lock:
            now = time.time()

            # 清理超出时间窗口的旧请求记录
            while self.requests and self.requests[0] < now - self.window_seconds:
                self.requests.popleft()

            if len(self.requests) < self.max_requests:
                self.requests.append(now)
                return True

            return False

    def wait_and_acquire(self) -> float:
        """
        等待直到获取请求许可

        Returns:
            实际等待的时间（秒）
        """
        wait_time = 0.0
        while not self.acquire():
            # 计算需要等待多久
            with self.lock:
                if self.requests:
                    oldest = self.requests[0]
                    now = time.time()
                    time_passed = now - oldest
                    if time_passed < self.window_seconds:
                        wait_time = self.window_seconds - time_passed + 0.1
                    else:
                        wait_time = 0.1
                else:
                    wait_time = 0.1

            logger.debug(f"[rate_limiter] 限流等待 {wait_time:.2f}s")
            time.sleep(wait_time)
            wait_time += wait_time

        return wait_time

    def reset(self) -> None:
        """重置限流器"""
        with self.lock:
            self.requests.clear()


# 全局限流器实例（默认每分钟60次）
_default_limiter: Optional[RateLimiter] = None
_default_limiter_lock = Lock()


def get_default_limiter() -> RateLimiter:
    """获取或创建全局默认限流器"""
    global _default_limiter
    with _default_limiter_lock:
        if _default_limiter is None:
            _default_limiter = RateLimiter(max_requests=60, window_seconds=60.0)
        return _default_limiter


def rate_limit(max_requests: int = 60, window_seconds: float = 60.0):
    """
    请求限流装饰器（滑动时间窗口）

    Args:
        max_requests: 时间窗口内允许的最大请求数
        window_seconds: 时间窗口大小（秒）

    Usage:
        @rate_limit(max_requests=30, window_seconds=60)
        def my_api_call():
            ...
    """
    limiter = RateLimiter(max_requests=max_requests, window_seconds=window_seconds)

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> T:
            wait_time = limiter.wait_and_acquire()
            if wait_time > 0:
                logger.debug(
                    f"[rate_limit] '{func.__name__}' 等待 {wait_time:.2f}s 后执行"
                )
            return func(*args, **kwargs)

        # 暴露限流器供外部配置
        wrapper._rate_limiter = limiter
        return wrapper

    return decorator


def exponential_backoff(
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    exponential_base: float = 2.0,
    retriable_exceptions: tuple = (),
):
    """
    指数退避重试装饰器

    Args:
        max_retries: 最大重试次数
        base_delay: 基础延迟（秒）
        max_delay: 最大延迟（秒）
        exponential_base: 指数基数
        retriable_exceptions: 可重试的异常类型元组

    Usage:
        @exponential_backoff(max_retries=3, retriable_exceptions=(requests.exceptions.Timeout,))
        def my_api_call():
            ...
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> T:
            last_exception = None

            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_exception = e

                    # 检查是否可重试
                    if retriable_exceptions and not isinstance(e, retriable_exceptions):
                        # 异常不在可重试列表中，不再重试
                        raise

                    if attempt >= max_retries:
                        logger.warning(
                            f"[exponential_backoff] '{func.__name__}' "
                            f"已达到最大重试次数 ({max_retries})，放弃重试"
                        )
                        raise

                    # 计算延迟时间
                    delay = min(base_delay * (exponential_base ** attempt), max_delay)

                    logger.debug(
                        f"[exponential_backoff] '{func.__name__}' "
                        f"第 {attempt + 1} 次尝试失败: {e}，"
                        f"等待 {delay:.2f}s 后重试..."
                    )

                    time.sleep(delay)

            # 理论上不会到达这里，但以防万一
            if last_exception:
                raise last_exception
            raise RuntimeError(f"'{func.__name__}' 重试后仍失败")

        return wrapper

    return decorator


def dry_run_mode(func: Callable[..., T]) -> Callable[..., T]:
    """
    Dry-run 模式装饰器

    配合全局 DRY_RUN 标志使用，跳过实际 API/网络请求。

    Usage:
        @dry_run_mode
        def my_api_call():
            ... # 不会实际执行
    """
    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        if _is_dry_run():
            logger.info(f"[dry_run] 跳过 '{func.__name__}' 的实际执行")
            return None
        return func(*args, **kwargs)

    return wrapper


# 全局 dry-run 标志
_dry_run: bool = False


def set_dry_run(enabled: bool) -> None:
    """设置 dry-run 模式"""
    global _dry_run
    _dry_run = enabled
    logger.info(f"[dry_run] Dry-run 模式: {'启用' if enabled else '禁用'}")


def _is_dry_run() -> bool:
    """获取当前 dry-run 状态"""
    return _dry_run


def is_dry_run() -> bool:
    """获取当前 dry-run 状态（公开接口）"""
    return _is_dry_run()
