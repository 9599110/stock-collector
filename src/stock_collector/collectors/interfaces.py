"""Collector 接口定义（面向 Services 层）."""

from __future__ import annotations

from typing import Any, Dict, Optional, Protocol

from stock_collector.core.http_client import HttpClient


class QuantitativeDataCollector(Protocol):
    """量化分析所需数据的采集接口."""

    def collect_quantitative_data(
        self,
        *,
        stock_code: str,
        client: HttpClient,
        use_proxy: Optional[bool] = None,
        request_interval: float = 0.5,
    ) -> Dict[str, Any]: ...

