"""麦蕊API统一管理器."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from ...core.http_client import HttpClient
from .instrument import InstrumentProvider
from .stock_list import StockListProvider
from .trading_calendar import TradingCalendarProvider
from .industry import IndustryProvider
from .concept import ConceptProvider


class MairuiApiManager:
    """
    麦蕊API统一管理器.

    管理所有麦蕊API接口Provider，提供统一的访问接口.
    """

    def __init__(
        self,
        http_client: HttpClient | None = None,
        licence: str | None = None,
        storage_type: str = "sqlite",
        auto_save: bool = True,
        use_proxy: bool | None = None,
        request_interval_min: float | None = None,
        request_interval_max: float | None = None,
        **kwargs,
    ):
        """
        初始化麦蕊API管理器.

        Args:
            http_client: HTTP客户端实例
            licence: API许可证（必需）
            storage_type: 存储类型 (sqlite/mysql/json)
            auto_save: 是否自动保存数据
            use_proxy: 是否使用代理IP，如果为None则从配置读取
            request_interval_min: 请求间隔最小值（秒），如果为None则从配置读取
            request_interval_max: 请求间隔最大值（秒），如果为None则从配置读取
            **kwargs: 其他HttpClient初始化参数
        """
        self.licence = licence
        self.storage_type = storage_type
        self.auto_save = auto_save
        self.http_client = http_client
        self.use_proxy = use_proxy
        self.request_interval_min = request_interval_min
        self.request_interval_max = request_interval_max
        self.kwargs = kwargs

        # 初始化各个Provider
        self.instrument = InstrumentProvider(
            http_client=http_client,
            licence=licence,
            storage_type=storage_type,
            auto_save=auto_save,
            use_proxy=use_proxy,
            request_interval_min=request_interval_min,
            request_interval_max=request_interval_max,
            **kwargs,
        )
        self.stock_list = StockListProvider(
            http_client=http_client,
            licence=licence,
            storage_type=storage_type,
            auto_save=auto_save,
            use_proxy=use_proxy,
            request_interval_min=request_interval_min,
            request_interval_max=request_interval_max,
            **kwargs,
        )
        self.trading_calendar = TradingCalendarProvider(
            http_client=http_client,
            licence=licence,
            storage_type=storage_type,
            auto_save=auto_save,
            use_proxy=use_proxy,
            request_interval_min=request_interval_min,
            request_interval_max=request_interval_max,
            **kwargs,
        )
        self.industry = IndustryProvider(
            http_client=http_client,
            licence=licence,
            storage_type=storage_type,
            auto_save=auto_save,
            use_proxy=use_proxy,
            request_interval_min=request_interval_min,
            request_interval_max=request_interval_max,
            **kwargs,
        )
        self.concept = ConceptProvider(
            http_client=http_client,
            licence=licence,
            storage_type=storage_type,
            auto_save=auto_save,
            use_proxy=use_proxy,
            request_interval_min=request_interval_min,
            request_interval_max=request_interval_max,
            **kwargs,
        )

    def collect_all(self) -> List[Dict[str, Any]]:
        """
        执行所有接口的采集任务.

        Returns:
            所有任务的采集结果列表
        """
        results = []

        # 执行各个Provider的采集任务
        providers = [
            self.instrument,
            self.stock_list,
            self.trading_calendar,
            self.industry,
            self.concept,
        ]

        for provider in providers:
            try:
                provider_results = provider.collect_all()
                results.extend(provider_results)
            except Exception as e:
                self.instrument.logger.error(f"执行 {provider.name} 采集失败: {str(e)}")

        return results

    def close(self):
        """关闭所有Provider."""
        self.instrument.close()
        self.stock_list.close()
        self.trading_calendar.close()
        self.industry.close()
        self.concept.close()

    def __enter__(self):
        """上下文管理器入口."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口."""
        self.close()

