"""东方财富API接口层."""

from .daily_market_trends import daily_market_trends
from .kline_technical_indicators import (
    fetch_all_macd,
    fetch_macd_data,
)
from .market_abnormal_movement import fetch_market_abnormal_movement
from .per_second_trade import fetch_per_second_trade
from .real_time_fund_flow import fetch_real_time_fund_flow
from .real_time_prices import fetch_real_time_prices
from .stock_period_change import (
    fetch_stock_15day_change,
    fetch_stock_period_change,
    fetch_stock_period_high_low_change,
)
from .today_market_overview import fetch_today_market_overview_page

__all__ = [
    "daily_market_trends",
    "fetch_all_macd",
    "fetch_macd_data",
    "fetch_market_abnormal_movement",
    "fetch_per_second_trade",
    "fetch_real_time_fund_flow",
    "fetch_real_time_prices",
    "fetch_stock_15day_change",
    "fetch_stock_period_change",
    "fetch_stock_period_high_low_change",
    "fetch_today_market_overview_page",
]

