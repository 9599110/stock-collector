#!/usr/bin/env python3
"""任务调度器运行脚本."""

from __future__ import annotations

import signal
import sys

from stock_collector.utils.script_utils import setup_project_path


setup_project_path()

from stock_collector.utils.interval import sleep_interval

from stock_collector.core import TaskManager
from stock_collector.utils.Logger import get_logger

# 任务运行脚本使用任务专用日志记录器，统一写入 task.log
TASK_LOGGER_NAME = "task"

logger = get_logger(TASK_LOGGER_NAME)

# 全局任务管理器
task_manager = None


def signal_handler(sig, frame):
    """信号处理函数."""
    logger.info("接收到停止信号，正在关闭任务调度器...")
    if task_manager:
        task_manager.stop()
    sys.exit(0)


def main():
    """主函数."""
    global task_manager

    # 注册信号处理
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    logger.info("=" * 60)
    logger.info("启动任务调度器")
    logger.info("=" * 60)

    try:
        # 创建并启动任务管理器
        task_manager = TaskManager()
        task_manager.start()

        # 列出已加载的任务
        tasks = task_manager.list_tasks()
        if tasks:
            logger.info(f"\n已加载 {len(tasks)} 个任务:")
            for task in tasks:
                logger.info(f"  - {task['id']}: {task['trigger']}")
        else:
            logger.warning("未加载任何任务，请检查配置文件")

        logger.info("\n任务调度器正在运行，按 Ctrl+C 停止...")

        # 保持运行
        while True:
            sleep_interval(1.0, variance=0.0)

    except KeyboardInterrupt:
        logger.info("\n接收到中断信号")
    except Exception as e:
        logger.error(f"运行错误: {e}", exc_info=True)
    finally:
        if task_manager:
            task_manager.stop()
        logger.info("任务调度器已停止")


if __name__ == "__main__":
    main()

