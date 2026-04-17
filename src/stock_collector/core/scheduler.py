"""任务调度系统."""

from __future__ import annotations

import threading
from datetime import datetime, time as dt_time
from typing import Any, Callable, Dict, List, Optional

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.date import DateTrigger

from ..utils.Logger import get_logger

# 任务相关日志统一使用 'task' 日志记录器，便于单独输出到 task.log
TASK_LOGGER_NAME = "task"

logger = get_logger(TASK_LOGGER_NAME)


class TaskScheduler:
    """
    任务调度器.

    支持定时任务、每日指定时间执行、间隔执行等功能.
    """

    def __init__(self, timezone: str = "Asia/Shanghai"):
        """
        初始化任务调度器.

        Args:
            timezone: 时区，默认为 Asia/Shanghai
        """
        self.scheduler = BackgroundScheduler(timezone=timezone)
        self.tasks: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.Lock()
        # 使用任务专用日志记录器
        self.logger = get_logger(TASK_LOGGER_NAME)

    def add_interval_task(
        self,
        task_id: str,
        func: Callable,
        seconds: Optional[int] = None,
        minutes: Optional[int] = None,
        hours: Optional[int] = None,
        args: Optional[tuple] = None,
        kwargs: Optional[Dict] = None,
        replace_existing: bool = True,
    ) -> bool:
        """
        添加间隔执行任务.

        Args:
            task_id: 任务ID
            func: 要执行的函数
            seconds: 间隔秒数
            minutes: 间隔分钟数
            hours: 间隔小时数
            args: 函数位置参数
            kwargs: 函数关键字参数
            replace_existing: 如果任务已存在是否替换

        Returns:
            是否添加成功
        """
        if not any([seconds, minutes, hours]):
            self.logger.error(f"任务 {task_id}: 必须指定至少一个时间间隔")
            return False

        try:
            with self._lock:
                if task_id in self.tasks and not replace_existing:
                    self.logger.warning(f"任务 {task_id} 已存在，跳过添加")
                    return False

                # 构建trigger参数，只包含非None的值
                trigger_kwargs = {}
                if seconds is not None:
                    trigger_kwargs["seconds"] = seconds
                if minutes is not None:
                    trigger_kwargs["minutes"] = minutes
                if hours is not None:
                    trigger_kwargs["hours"] = hours
                
                trigger = IntervalTrigger(**trigger_kwargs)
                self.scheduler.add_job(
                    func=func,
                    trigger=trigger,
                    id=task_id,
                    args=args or (),
                    kwargs=kwargs or {},
                    replace_existing=replace_existing,
                )

                self.tasks[task_id] = {
                    "id": task_id,
                    "type": "interval",
                    "trigger": f"每{hours or 0}小时{minutes or 0}分钟{seconds or 0}秒",
                    "func": func.__name__,
                }

                self.logger.info(f"添加间隔任务: {task_id}, 触发: {self.tasks[task_id]['trigger']}")
                return True

        except Exception as e:
            self.logger.error(f"添加间隔任务失败 {task_id}: {str(e)}")
            return False

    def add_daily_task(
        self,
        task_id: str,
        func: Callable,
        time: dt_time,
        args: Optional[tuple] = None,
        kwargs: Optional[Dict] = None,
        replace_existing: bool = True,
    ) -> bool:
        """
        添加每日指定时间执行的任务.

        Args:
            task_id: 任务ID
            func: 要执行的函数
            time: 执行时间（datetime.time对象）
            args: 函数位置参数
            kwargs: 函数关键字参数
            replace_existing: 如果任务已存在是否替换

        Returns:
            是否添加成功
        """
        try:
            with self._lock:
                if task_id in self.tasks and not replace_existing:
                    self.logger.warning(f"任务 {task_id} 已存在，跳过添加")
                    return False

                trigger = CronTrigger(hour=time.hour, minute=time.minute, second=time.second)
                self.scheduler.add_job(
                    func=func,
                    trigger=trigger,
                    id=task_id,
                    args=args or (),
                    kwargs=kwargs or {},
                    replace_existing=replace_existing,
                )

                self.tasks[task_id] = {
                    "id": task_id,
                    "type": "daily",
                    "trigger": f"每日 {time.strftime('%H:%M:%S')}",
                    "func": func.__name__,
                }

                self.logger.info(f"添加每日任务: {task_id}, 执行时间: {time.strftime('%H:%M:%S')}")
                return True

        except Exception as e:
            self.logger.error(f"添加每日任务失败 {task_id}: {str(e)}")
            return False

    def add_cron_task(
        self,
        task_id: str,
        func: Callable,
        year: Optional[str] = None,
        month: Optional[str] = None,
        day: Optional[str] = None,
        week: Optional[str] = None,
        day_of_week: Optional[str] = None,
        hour: Optional[str] = None,
        minute: Optional[str] = None,
        second: Optional[str] = None,
        args: Optional[tuple] = None,
        kwargs: Optional[Dict] = None,
        replace_existing: bool = True,
    ) -> bool:
        """
        添加Cron表达式任务.

        Args:
            task_id: 任务ID
            func: 要执行的函数
            year: 年份（cron表达式）
            month: 月份（1-12或cron表达式）
            day: 日期（1-31或cron表达式）
            week: 周（ISO周数或cron表达式）
            day_of_week: 星期几（0-6或mon-sun或cron表达式）
            hour: 小时（0-23或cron表达式）
            minute: 分钟（0-59或cron表达式）
            second: 秒（0-59或cron表达式）
            args: 函数位置参数
            kwargs: 函数关键字参数
            replace_existing: 如果任务已存在是否替换

        Returns:
            是否添加成功
        """
        try:
            with self._lock:
                if task_id in self.tasks and not replace_existing:
                    self.logger.warning(f"任务 {task_id} 已存在，跳过添加")
                    return False

                trigger = CronTrigger(
                    year=year,
                    month=month,
                    day=day,
                    week=week,
                    day_of_week=day_of_week,
                    hour=hour,
                    minute=minute,
                    second=second,
                )
                self.scheduler.add_job(
                    func=func,
                    trigger=trigger,
                    id=task_id,
                    args=args or (),
                    kwargs=kwargs or {},
                    replace_existing=replace_existing,
                )

                self.tasks[task_id] = {
                    "id": task_id,
                    "type": "cron",
                    "trigger": f"cron: {hour or '*'}:{minute or '*'}:{second or '*'}",
                    "func": func.__name__,
                }

                self.logger.info(f"添加Cron任务: {task_id}")
                return True

        except Exception as e:
            self.logger.error(f"添加Cron任务失败 {task_id}: {str(e)}")
            return False

    def add_one_time_task(
        self,
        task_id: str,
        func: Callable,
        run_date: datetime,
        args: Optional[tuple] = None,
        kwargs: Optional[Dict] = None,
        replace_existing: bool = True,
    ) -> bool:
        """
        添加一次性任务（在指定时间执行一次）.

        Args:
            task_id: 任务ID
            func: 要执行的函数
            run_date: 执行时间
            args: 函数位置参数
            kwargs: 函数关键字参数
            replace_existing: 如果任务已存在是否替换

        Returns:
            是否添加成功
        """
        try:
            with self._lock:
                if task_id in self.tasks and not replace_existing:
                    self.logger.warning(f"任务 {task_id} 已存在，跳过添加")
                    return False

                trigger = DateTrigger(run_date=run_date)
                self.scheduler.add_job(
                    func=func,
                    trigger=trigger,
                    id=task_id,
                    args=args or (),
                    kwargs=kwargs or {},
                    replace_existing=replace_existing,
                )

                self.tasks[task_id] = {
                    "id": task_id,
                    "type": "once",
                    "trigger": f"一次性: {run_date.strftime('%Y-%m-%d %H:%M:%S')}",
                    "func": func.__name__,
                }

                self.logger.info(f"添加一次性任务: {task_id}, 执行时间: {run_date}")
                return True

        except Exception as e:
            self.logger.error(f"添加一次性任务失败 {task_id}: {str(e)}")
            return False

    def remove_task(self, task_id: str) -> bool:
        """
        移除任务.

        Args:
            task_id: 任务ID

        Returns:
            是否移除成功
        """
        try:
            with self._lock:
                if task_id not in self.tasks:
                    self.logger.warning(f"任务 {task_id} 不存在")
                    return False

                self.scheduler.remove_job(task_id)
                del self.tasks[task_id]
                self.logger.info(f"移除任务: {task_id}")
                return True

        except Exception as e:
            self.logger.error(f"移除任务失败 {task_id}: {str(e)}")
            return False

    def get_task(self, task_id: str) -> Optional[Dict[str, Any]]:
        """
        获取任务信息.

        Args:
            task_id: 任务ID

        Returns:
            任务信息字典，如果不存在返回None
        """
        return self.tasks.get(task_id)

    def list_tasks(self) -> List[Dict[str, Any]]:
        """
        列出所有任务.

        Returns:
            任务列表
        """
        return list(self.tasks.values())

    def start(self):
        """启动调度器."""
        if not self.scheduler.running:
            self.scheduler.start()
            self.logger.info("任务调度器已启动")

    def stop(self, wait: bool = True):
        """
        停止调度器.

        Args:
            wait: 是否等待正在执行的任务完成
        """
        if self.scheduler.running:
            self.scheduler.shutdown(wait=wait)
            self.logger.info("任务调度器已停止")

    def pause(self):
        """暂停调度器."""
        if self.scheduler.running:
            self.scheduler.pause()
            self.logger.info("任务调度器已暂停")

    def resume(self):
        """恢复调度器."""
        if self.scheduler.running:
            self.scheduler.resume()
            self.logger.info("任务调度器已恢复")

    def is_running(self) -> bool:
        """
        检查调度器是否正在运行.

        Returns:
            是否正在运行
        """
        return self.scheduler.running

    def __enter__(self):
        """上下文管理器入口."""
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口."""
        self.stop()

