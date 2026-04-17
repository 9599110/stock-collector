"""数据收集服务

统一的数据收集接口，整合各种数据源的收集逻辑
"""

from __future__ import annotations

from typing import Optional, Dict, Any

from stock_collector.core.http_client import HttpClient
from stock_collector.collectors.eastmoney_quantitative_collector import (
    EastMoneyQuantitativeCollector,
)
from stock_collector.collectors.interfaces import QuantitativeDataCollector


class CollectionService:
    """数据收集服务
    
    提供统一的数据收集接口，整合五档价格、资金流、秒成交等数据的收集
    """
    
    def __init__(
        self,
        client: Optional[HttpClient] = None,
        quantitative_collector: Optional[QuantitativeDataCollector] = None,
    ):
        """初始化收集服务
        
        Args:
            client: HttpClient实例，如果为None则创建新实例
            quantitative_collector: 量化采集 collector，如果为 None 则使用 EastMoney 默认实现
        """
        if client is None:
            self.client = HttpClient(load_proxies_from_file=True)
        else:
            self.client = client

        self.quantitative_collector: QuantitativeDataCollector = (
            quantitative_collector or EastMoneyQuantitativeCollector()
        )
    
    def collect_quantitative_data(
        self,
        stock_code: str,
        use_proxy: Optional[bool] = None,
        request_interval: float = 0.5
    ) -> Dict[str, Any]:
        """收集量化分析所需的所有数据
        
        统一的数据收集接口，替代分散的收集逻辑
        
        Args:
            stock_code: 股票代码（6位数字）
            use_proxy: 是否使用代理
            request_interval: 每次请求之间的间隔（秒），默认0.5秒
        
        Returns:
            包含收集到的数据的字典：
            - success: bool - 是否成功
            - code: str - 股票代码
            - price_df: pd.DataFrame - 五档价格数据
            - fund_flow_df: pd.DataFrame - 资金流数据
            - per_second_data: List[Dict] - 秒成交数据
            - pre_price: float - 前收盘价
            - error: Optional[str] - 错误信息
            - timing: Dict[str, float] - 各步骤耗时
        """
        return self.quantitative_collector.collect_quantitative_data(
            stock_code=stock_code,
            client=self.client,
            use_proxy=use_proxy,
            request_interval=request_interval,
        )

