"""通用线程池任务执行器.

提供异步任务执行功能，用于将耗时的任务（如存库操作）放到线程池中并发执行。

使用示例：
    from stock_collector.core.thread_pool_executor import get_thread_pool_executor
    
    executor = get_thread_pool_executor()
    
    # 提交任务异步执行
    future = executor.submit(save_to_database, data)
    
    # 继续执行其他操作，不等待存库完成
    
    # 需要时等待结果
    result = future.result()  # 阻塞等待结果
    
    # 或者批量提交多个任务
    futures = []
    for data in data_list:
        future = executor.submit(save_to_database, data)
        futures.append(future)
    
    # 等待所有任务完成
    executor.wait_all(futures)
    
    # 或者获取所有结果
    results = executor.get_results(futures)
"""

from __future__ import annotations

import threading
from concurrent.futures import Future, ThreadPoolExecutor, as_completed
from typing import Any, Callable, List, Optional, TypeVar

from ..utils.Logger import get_logger

logger = get_logger(__name__)

T = TypeVar("T")


class ThreadPoolTaskExecutor:
    """
    通用线程池任务执行器.
    
    用于异步执行耗时任务（如存库操作），提高主线程的执行效率。
    
    特性：
    - 默认10个线程
    - 支持提交任务异步执行
    - 支持等待所有任务完成
    - 支持获取任务结果
    - 支持错误处理和日志记录
    - 线程安全，支持多线程环境
    """

    def __init__(self, max_workers: int = 10, thread_name_prefix: str = "TaskExecutor"):
        """
        初始化线程池执行器.
        
        Args:
            max_workers: 最大线程数，默认10
            thread_name_prefix: 线程名称前缀，默认 "TaskExecutor"
        """
        self.max_workers = max_workers
        self.thread_name_prefix = thread_name_prefix
        self._executor: Optional[ThreadPoolExecutor] = None
        self._lock = threading.Lock()
        self._shutdown = False
        self._submitted_tasks: List[Future] = []  # 跟踪所有提交的任务

    def _get_executor(self) -> ThreadPoolExecutor:
        """
        获取线程池执行器（懒加载，线程安全）.
        
        Returns:
            ThreadPoolExecutor 实例
        """
        if self._executor is None or self._shutdown:
            with self._lock:
                if self._executor is None or self._shutdown:
                    self._executor = ThreadPoolExecutor(
                        max_workers=self.max_workers,
                        thread_name_prefix=self.thread_name_prefix,
                    )
                    self._shutdown = False
                    logger.debug(
                        f"创建线程池执行器: max_workers={self.max_workers}, "
                        f"thread_name_prefix={self.thread_name_prefix}"
                    )
        return self._executor

    def submit(
        self,
        fn: Callable[..., T],
        *args: Any,
        **kwargs: Any,
    ) -> Future[T]:
        """
        提交任务到线程池异步执行.
        
        Args:
            fn: 要执行的函数
            *args: 函数的位置参数
            **kwargs: 函数的关键字参数
            
        Returns:
            Future 对象，可以通过 result() 方法获取结果
            
        Raises:
            RuntimeError: 如果执行器已关闭
        """
        if self._shutdown:
            raise RuntimeError("线程池执行器已关闭，无法提交新任务")
        
        executor = self._get_executor()
        
        # 包装函数，添加错误处理和日志
        def wrapped_fn(*args, **kwargs):
            try:
                logger.debug(f"开始执行任务: {fn.__name__}")
                result = fn(*args, **kwargs)
                logger.debug(f"任务执行完成: {fn.__name__}")
                return result
            except Exception as e:
                logger.error(f"任务执行失败: {fn.__name__}, 错误: {str(e)}", exc_info=True)
                raise  # 重新抛出异常，让 Future 可以捕获
        
        future = executor.submit(wrapped_fn, *args, **kwargs)
        # 跟踪提交的任务
        with self._lock:
            self._submitted_tasks.append(future)
        logger.debug(f"任务已提交到线程池: {fn.__name__}")
        return future

    def submit_many(
        self,
        fn: Callable[..., T],
        args_list: List[tuple],
        kwargs_list: Optional[List[dict]] = None,
    ) -> List[Future[T]]:
        """
        批量提交任务到线程池.
        
        Args:
            fn: 要执行的函数
            args_list: 参数列表，每个元素是一个元组，包含位置参数
            kwargs_list: 关键字参数列表，每个元素是一个字典，包含关键字参数
                        如果为 None，则所有任务都不使用关键字参数
            
        Returns:
            Future 对象列表
            
        Example:
            # 提交多个存库任务
            futures = executor.submit_many(
                save_to_database,
                args_list=[(data1,), (data2,), (data3,)],
            )
        """
        if self._shutdown:
            raise RuntimeError("线程池执行器已关闭，无法提交新任务")
        
        futures = []
        if kwargs_list is None:
            kwargs_list = [{}] * len(args_list)
        
        if len(args_list) != len(kwargs_list):
            raise ValueError("args_list 和 kwargs_list 的长度必须相同")
        
        for args, kwargs in zip(args_list, kwargs_list):
            future = self.submit(fn, *args, **kwargs)
            futures.append(future)
        
        logger.debug(f"批量提交了 {len(futures)} 个任务到线程池")
        return futures

    def wait_all(self, futures: List[Future[T]], timeout: Optional[float] = None) -> None:
        """
        等待所有任务完成.
        
        Args:
            futures: Future 对象列表
            timeout: 超时时间（秒），如果为 None 则无限等待
            
        Raises:
            TimeoutError: 如果超时
        """
        if not futures:
            return
        
        logger.debug(f"等待 {len(futures)} 个任务完成...")
        
        # 使用 as_completed 等待所有任务完成
        completed_count = 0
        for future in as_completed(futures, timeout=timeout):
            completed_count += 1
            try:
                future.result()  # 获取结果，如果有异常会抛出
            except Exception as e:
                logger.error(f"任务执行失败: {str(e)}", exc_info=True)
                # 继续等待其他任务完成，不中断
        
        logger.debug(f"所有任务已完成: {completed_count}/{len(futures)}")

    def get_results(
        self,
        futures: List[Future[T]],
        timeout: Optional[float] = None,
        raise_on_error: bool = False,
    ) -> List[Optional[T]]:
        """
        获取所有任务的结果.
        
        Args:
            futures: Future 对象列表
            timeout: 超时时间（秒），如果为 None 则无限等待
            raise_on_error: 如果为 True，遇到错误时抛出异常；如果为 False，返回 None
            
        Returns:
            结果列表，如果任务失败且 raise_on_error=False，对应位置为 None
            
        Raises:
            TimeoutError: 如果超时
            Exception: 如果 raise_on_error=True 且任务失败
        """
        if not futures:
            return []
        
        results = []
        for future in as_completed(futures, timeout=timeout):
            try:
                result = future.result()
                results.append(result)
            except Exception as e:
                logger.error(f"获取任务结果失败: {str(e)}", exc_info=True)
                if raise_on_error:
                    raise
                results.append(None)
        
        logger.debug(f"获取了 {len(results)} 个任务结果")
        return results

    def shutdown(self, wait: bool = True, timeout: Optional[float] = None) -> None:
        """
        关闭线程池执行器.
        
        Args:
            wait: 是否等待所有任务完成，默认 True
            timeout: 等待超时时间（秒），如果为 None 则无限等待
        """
        with self._lock:
            if self._executor is not None and not self._shutdown:
                logger.debug("正在关闭线程池执行器...")
                self._shutdown = True
                self._executor.shutdown(wait=wait, timeout=timeout)
                self._executor = None
                logger.info("线程池执行器已关闭")

    def __enter__(self):
        """上下文管理器入口."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口."""
        self.shutdown(wait=True)

    def get_pending_task_count(self) -> int:
        """
        获取线程池中剩余（未完成）的任务数量.
        
        Returns:
            未完成的任务数量
        """
        with self._lock:
            if not self._submitted_tasks:
                return 0
            # 过滤出未完成的任务
            pending_tasks = [f for f in self._submitted_tasks if not f.done()]
            return len(pending_tasks)
    
    def get_total_task_count(self) -> int:
        """
        获取线程池中总任务数量（包括已完成和未完成的）.
        
        Returns:
            总任务数量
        """
        with self._lock:
            return len(self._submitted_tasks) if self._submitted_tasks else 0
    
    def get_completed_task_count(self) -> int:
        """
        获取已完成的任务数量.
        
        Returns:
            已完成的任务数量
        """
        with self._lock:
            if not self._submitted_tasks:
                return 0
            # 过滤出已完成的任务
            completed_tasks = [f for f in self._submitted_tasks if f.done()]
            return len(completed_tasks)
    
    def cleanup_completed_tasks(self, max_keep: int = 1000) -> int:
        """
        清理已完成的任务，避免内存泄漏.
        
        Args:
            max_keep: 最多保留的任务数量（包括已完成和未完成的），默认1000
            
        Returns:
            清理的任务数量
        """
        with self._lock:
            if not self._submitted_tasks:
                return 0
            
            original_count = len(self._submitted_tasks)
            
            # 如果任务数量超过限制，清理已完成的任务
            if original_count > max_keep:
                # 保留未完成的任务和最近完成的任务
                pending_tasks = [f for f in self._submitted_tasks if not f.done()]
                completed_tasks = [f for f in self._submitted_tasks if f.done()]
                
                # 保留最近的已完成任务
                keep_completed = max(0, max_keep - len(pending_tasks))
                if len(completed_tasks) > keep_completed:
                    # 保留最近的已完成任务
                    completed_tasks = completed_tasks[-keep_completed:]
                
                # 合并：未完成的任务 + 最近的已完成任务
                self._submitted_tasks = pending_tasks + completed_tasks
                
                cleaned_count = original_count - len(self._submitted_tasks)
                if cleaned_count > 0:
                    logger.debug(f"清理了 {cleaned_count} 个已完成的任务")
                return cleaned_count
            
            return 0
    
    def __del__(self):
        """析构函数，确保资源释放."""
        try:
            self.shutdown(wait=False)
        except Exception:
            pass


# 全局线程池执行器实例（默认10个线程）
_global_executor: Optional[ThreadPoolTaskExecutor] = None
_executor_lock = threading.Lock()


def get_thread_pool_executor(
    max_workers: int = 10,
    thread_name_prefix: str = "TaskExecutor",
    create_new: bool = False,
) -> ThreadPoolTaskExecutor:
    """
    获取全局线程池执行器实例（单例模式）.
    
    Args:
        max_workers: 最大线程数，默认10（仅在首次创建时生效）
        thread_name_prefix: 线程名称前缀，默认 "TaskExecutor"（仅在首次创建时生效）
        create_new: 如果为 True，创建新实例；如果为 False，返回全局单例
        
    Returns:
        ThreadPoolTaskExecutor 实例
        
    Example:
        # 获取全局执行器（单例）
        executor = get_thread_pool_executor()
        
        # 提交任务异步执行
        future = executor.submit(save_to_database, data)
        
        # 创建新的执行器（独立线程池）
        new_executor = get_thread_pool_executor(max_workers=20, create_new=True)
    """
    global _global_executor
    
    if create_new:
        return ThreadPoolTaskExecutor(
            max_workers=max_workers,
            thread_name_prefix=thread_name_prefix,
        )
    
    if _global_executor is None:
        with _executor_lock:
            if _global_executor is None:
                _global_executor = ThreadPoolTaskExecutor(
                    max_workers=max_workers,
                    thread_name_prefix=thread_name_prefix,
                )
                logger.info(f"创建全局线程池执行器: max_workers={max_workers}")
    
    return _global_executor


def shutdown_thread_pool_executor(wait: bool = True, timeout: Optional[float] = None) -> None:
    """
    关闭全局线程池执行器.
    
    Args:
        wait: 是否等待所有任务完成，默认 True
        timeout: 等待超时时间（秒），如果为 None 则无限等待
    """
    global _global_executor
    
    with _executor_lock:
        if _global_executor is not None:
            _global_executor.shutdown(wait=wait, timeout=timeout)
            _global_executor = None
            logger.info("全局线程池执行器已关闭")

