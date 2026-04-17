"""任务管理器."""

from __future__ import annotations

from datetime import datetime, time as dt_time
from typing import Optional

# 延迟导入 scheduler，避免在不需要时触发 apscheduler 依赖
try:
    from .scheduler import TaskScheduler
except ImportError:
    TaskScheduler = None  # 如果 apscheduler 未安装，设置为 None
from .task_executor import get_executor
from ..config import load_config
from ..utils.Logger import get_logger

# 任务相关日志统一使用 'task' 日志记录器
TASK_LOGGER_NAME = "task"

logger = get_logger(TASK_LOGGER_NAME)


class TaskManager:
    """
    任务管理器.

    负责从配置加载任务并注册到调度器.
    """

    def __init__(self, scheduler: Optional[TaskScheduler] = None):
        """
        初始化任务管理器.

        Args:
            scheduler: 任务调度器实例，如果为None则创建新实例
        """
        self.config = load_config()
        self.scheduler = scheduler or TaskScheduler(
            timezone=self.config.scheduler.timezone
        )
        self.executor = get_executor()
        # 使用任务专用日志记录器
        self.logger = get_logger(TASK_LOGGER_NAME)

    def load_tasks_from_config(self) -> int:
        """
        从配置文件加载任务并注册到调度器.

        Returns:
            成功加载的任务数量
        """
        if not self.config.scheduler.enabled:
            self.logger.info("调度器未启用，跳过任务加载")
            return 0

        loaded_count = 0
        tasks = self.config.scheduler.tasks or []
        for task_config in tasks:
            if not task_config.enabled:
                self.logger.debug(f"任务 {task_config.id} 已禁用，跳过")
                continue

            try:
                # 创建任务执行函数（使用闭包捕获配置值）
                provider_name = task_config.provider
                task_name = task_config.task_name

                def task_func():
                    return self.executor.execute_provider_task(
                        provider_name=provider_name, task_name=task_name
                    )

                # 根据任务类型注册任务
                if task_config.type == "interval":
                    success = self.scheduler.add_interval_task(
                        task_id=task_config.id,
                        func=task_func,
                        seconds=task_config.interval_seconds,
                        minutes=task_config.interval_minutes,
                        hours=task_config.interval_hours,
                    )
                elif task_config.type == "daily":
                    # 解析时间字符串
                    time_parts = task_config.daily_time.split(":")
                    hour = int(time_parts[0])
                    minute = int(time_parts[1]) if len(time_parts) > 1 else 0
                    second = int(time_parts[2]) if len(time_parts) > 2 else 0
                    task_time = dt_time(hour, minute, second)

                    success = self.scheduler.add_daily_task(
                        task_id=task_config.id,
                        func=task_func,
                        time=task_time,
                    )
                elif task_config.type == "cron":
                    success = self.scheduler.add_cron_task(
                        task_id=task_config.id,
                        func=task_func,
                        hour=task_config.cron_hour,
                        minute=task_config.cron_minute,
                        second=task_config.cron_second,
                        day_of_week=task_config.cron_day_of_week,
                    )
                elif task_config.type == "once":
                    # 解析日期时间字符串
                    run_date = datetime.strptime(
                        task_config.once_datetime, "%Y-%m-%d %H:%M:%S"
                    )
                    success = self.scheduler.add_one_time_task(
                        task_id=task_config.id,
                        func=task_func,
                        run_date=run_date,
                    )
                else:
                    self.logger.error(
                        f"未知的任务类型: {task_config.type}, 任务ID: {task_config.id}"
                    )
                    success = False

                if success:
                    loaded_count += 1
                    self.logger.info(
                        f"成功加载任务: {task_config.id} ({task_config.name})"
                    )
                else:
                    self.logger.error(f"加载任务失败: {task_config.id}")

            except Exception as e:
                self.logger.error(
                    f"加载任务失败 {task_config.id}: {str(e)}", exc_info=True
                )

        self.logger.info(f"从配置加载了 {loaded_count} 个任务")
        return loaded_count

    def start(self):
        """启动任务管理器."""
        if self.config.scheduler.enabled:
            self.load_tasks_from_config()
            self.scheduler.start()
            self.logger.info("任务管理器已启动")
        else:
            self.logger.info("调度器未启用，任务管理器未启动")

    def stop(self, wait: bool = True):
        """停止任务管理器."""
        self.scheduler.stop(wait=wait)
        self.logger.info("任务管理器已停止")

    def list_tasks(self):
        """列出所有任务."""
        return self.scheduler.list_tasks()

    def __enter__(self):
        """上下文管理器入口."""
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口."""
        self.stop()

