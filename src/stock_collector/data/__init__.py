"""数据解析模块.

提供股票数据解析相关的工具函数，包括：
- 日志文件解析
- 交易数据拆分
- 数据格式转换
- 历史数据分表管理
"""

from __future__ import annotations

from .log_parser import (
    parse_log_file,
    split_auction_and_trading_data,
)
from .history_data_manager import (
    HistoryDataManager,
    create_history_data_manager,
    HISTORY_DATA_COLUMNS,
)

__all__ = [
    "parse_log_file",
    "split_auction_and_trading_data",
    "HistoryDataManager",
    "create_history_data_manager",
    "HISTORY_DATA_COLUMNS",
]

