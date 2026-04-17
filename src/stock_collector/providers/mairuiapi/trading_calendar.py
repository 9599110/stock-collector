"""交易日历接口 (https://www.mairuiapi.com/hsdata)."""

from __future__ import annotations

from typing import Any, Dict, List

from ...core.http_client import HttpClient
from .base import MairuiBaseProvider


class TradingCalendarProvider(MairuiBaseProvider):
    """
    交易日历Provider.

    接口: /hsstock/trading_calendar/{licence}
    功能: 获取交易日历
    数据更新: 每日1点
    """

    def __init__(
        self,
        http_client: HttpClient | None = None,
        licence: str | None = None,
        storage_type: str = "sqlite",
        auto_save: bool = True,
        **kwargs,
    ):
        """
        初始化交易日历Provider.

        Args:
            http_client: HTTP客户端实例
            licence: API许可证（必需）
            storage_type: 存储类型 (sqlite/mysql/json)
            auto_save: 是否自动保存数据
            **kwargs: 其他HttpClient初始化参数
        """
        super().__init__(
            name="mairui_trading_calendar",
            endpoint="/hsstock/trading_calendar",
            http_client=http_client,
            licence=licence,
            storage_type=storage_type,
            auto_save=auto_save,
            **kwargs,
        )

    def get_tasks(self) -> List[Dict[str, Any]]:
        """
        获取所有采集任务列表.

        Returns:
            任务列表
        """
        if not self.licence:
            self.logger.error("licence未配置，无法创建任务")
            return []

        return [
            {
                "name": "交易日历",
                "endpoint": self.endpoint,
                "method": "GET",
                "description": "获取交易日历",
            }
        ]

    def _save_data(
        self, task: Dict[str, Any], data: Any, status_code: int
    ) -> bool:
        """
        保存交易日历数据.

        Args:
            task: 任务信息
            data: 响应数据
            status_code: HTTP状态码

        Returns:
            是否保存成功
        """
        try:
            # 记录API调用
            self.storage.record_api_call(
                provider=self.name,
                endpoint=self.endpoint,
                status_code=status_code,
                success=True,
                data_count=len(data) if isinstance(data, list) else 0,
            )

            # 保存交易日历
            if isinstance(data, list):
                count = self.storage.batch_save("trading_calendar", data)
                self.logger.info(f"已保存交易日历: {count} 条")
            else:
                self.storage.save("trading_calendar", data)
                self.logger.info("已保存交易日历")

            return True

        except Exception as e:
            self.logger.error(f"保存数据失败: {str(e)}")
            return False

