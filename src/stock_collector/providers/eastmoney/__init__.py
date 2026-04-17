"""东方财富数据提供者模块.

模块结构:
- api/: API接口层，提供底层API调用
- collectors/: 数据采集层，提供数据采集和存储功能
- analyzers/: 数据分析层，提供数据分析功能
"""

# API层导出
from .api.daily_market_trends import daily_market_trends
from .api.today_market_overview import fetch_today_market_overview_page
from .api.per_second_trade import fetch_per_second_trade
from .api.real_time_prices import fetch_real_time_prices, format_real_time_prices
from .api.real_time_fund_flow import fetch_real_time_fund_flow, format_real_time_fund_flow

# Collectors层导出
from .collectors.market_overview_collector import (
    collect_and_save_today_market_overview,
    sync_market_overview_with_history,
    FIELD_NAME_MAPPING,
)
from .collectors.history_market_trends import (
    is_history_data_exists,
    collect_history_market_trends,
    get_history_market_trends,
)
from .collectors.realtime_stock_monitor import RealtimeStockMonitor

# 工具函数导出
from .utils import (
    convert_stock_code_to_market_code,
    format_number_with_separator,
    is_trading_time,
)

__all__ = [
    # API层
    "daily_market_trends",
    "fetch_today_market_overview_page",
    "fetch_per_second_trade",
    "fetch_real_time_prices",
    "format_real_time_prices",
    "fetch_real_time_fund_flow",
    "format_real_time_fund_flow",
    # Collectors层
    "collect_and_save_today_market_overview",
    "sync_market_overview_with_history",
    "FIELD_NAME_MAPPING",
    "is_history_data_exists",
    "collect_history_market_trends",
    "get_history_market_trends",
    "RealtimeStockMonitor",
    # 工具函数
    "convert_stock_code_to_market_code",
    "format_number_with_separator",
    "is_trading_time",
]
