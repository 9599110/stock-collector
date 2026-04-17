"""任务执行器."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from .provider import BaseProvider
from ..utils.Logger import get_logger

# 任务相关日志统一使用 'task' 日志记录器
TASK_LOGGER_NAME = "task"

logger = get_logger(TASK_LOGGER_NAME)


class TaskExecutor:
    """
    任务执行器.

    用于执行Provider的采集任务.
    """

    def __init__(self):
        """初始化任务执行器."""
        # 使用任务专用日志记录器
        self.logger = get_logger(TASK_LOGGER_NAME)
        self.execution_history: List[Dict[str, Any]] = []

    def execute_provider_task(
        self,
        provider_name: str,
        task_name: Optional[str] = None,
        **provider_kwargs,
    ) -> Dict[str, Any]:
        """
        执行Provider的采集任务.

        Args:
            provider_name: Provider名称
            task_name: 任务名称，如果为None则执行所有任务
            **provider_kwargs: Provider初始化参数

        Returns:
            执行结果字典
        """
        start_time = datetime.now()
        execution_id = f"{provider_name}_{start_time.strftime('%Y%m%d_%H%M%S')}"

        try:
            self.logger.info(f"开始执行任务: {execution_id}, Provider: {provider_name}")

            # 延迟导入，避免循环导入
            from ..providers import get_provider
            
            # 获取Provider实例
            provider = get_provider(provider_name, **provider_kwargs)

            # 执行任务
            if task_name:
                # 执行指定任务
                tasks = provider.get_tasks()
                task = next((t for t in tasks if t.get("name") == task_name), None)
                if not task:
                    raise ValueError(f"任务 '{task_name}' 不存在于Provider '{provider_name}'")
                results = [provider.collect(task)]
            else:
                # 执行所有任务
                results = provider.collect_all()

            # 统计结果
            success_count = sum(1 for r in results if r.get("success", False))
            fail_count = len(results) - success_count

            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()

            result = {
                "execution_id": execution_id,
                "provider_name": provider_name,
                "task_name": task_name,
                "start_time": start_time,
                "end_time": end_time,
                "duration": duration,
                "success": True,
                "total_tasks": len(results),
                "success_count": success_count,
                "fail_count": fail_count,
                "results": results,
            }

            self.logger.info(
                f"任务执行完成: {execution_id}, "
                f"成功={success_count}/{len(results)}, "
                f"耗时={duration:.2f}秒"
            )

            # 记录执行历史
            self.execution_history.append(result)
            # 只保留最近100条记录
            if len(self.execution_history) > 100:
                self.execution_history.pop(0)

            # 关闭Provider
            provider.close()

            return result

        except Exception as e:
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()

            result = {
                "execution_id": execution_id,
                "provider_name": provider_name,
                "task_name": task_name,
                "start_time": start_time,
                "end_time": end_time,
                "duration": duration,
                "success": False,
                "error": str(e),
                "results": [],
            }

            self.logger.error(f"任务执行失败: {execution_id}, 错误: {str(e)}")

            # 记录执行历史
            self.execution_history.append(result)
            if len(self.execution_history) > 100:
                self.execution_history.pop(0)

            return result

    def get_execution_history(
        self, limit: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        获取执行历史.

        Args:
            limit: 返回的记录数限制

        Returns:
            执行历史列表
        """
        history = self.execution_history
        if limit:
            history = history[-limit:]
        return history

    def clear_history(self):
        """清空执行历史."""
        self.execution_history.clear()
        self.logger.info("执行历史已清空")


# 全局任务执行器实例
_executor = TaskExecutor()


def get_executor() -> TaskExecutor:
    """
    获取全局任务执行器实例.

    Returns:
        TaskExecutor实例
    """
    return _executor

