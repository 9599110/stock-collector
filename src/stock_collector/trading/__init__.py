"""交易分析模块.

提供股票交易数据分析功能，包括：
- 集合竞价分析
- 交易行为分析（对倒、出货、吸筹）
- 交易模式判断
"""

from __future__ import annotations

from .auction_analyzer import (
    analyze_auction_game,
    analyze_auction_pattern,
    AuctionGameResult,
    AuctionPatternResult,
)
from .behavior_analyzer import (
    analyze_trading_behavior,
    TradingBehaviorResult,
)
from .broker_interface import (
    Account,
    BrokerInterface,
    MockBroker,
    Order,
    OrderSide,
    OrderStatus,
    OrderType,
    Position,
)
from .open_flush import (
    click_trade_button,
    get_flush_window_info,
    open_flush_app,
    open_flush_and_trade,
)
from .risk_manager import RiskConfig, RiskManager
from .utils import (
    extract_auction_data,
    extract_trading_data,
    prepare_trading_dataframe,
)

__all__ = [
    # 分析功能
    "analyze_auction_game",
    "analyze_auction_pattern",
    "analyze_trading_behavior",
    "AuctionGameResult",
    "AuctionPatternResult",
    "TradingBehaviorResult",
    # 工具函数
    "extract_auction_data",
    "extract_trading_data",
    "prepare_trading_dataframe",
    # 同花顺操作
    "open_flush_app",
    "open_flush_and_trade",
    "click_trade_button",
    "get_flush_window_info",
    # 券商接口
    "BrokerInterface",
    "MockBroker",
    "Order",
    "OrderSide",
    "OrderStatus",
    "OrderType",
    "Account",
    "Position",
    # 风控
    "RiskManager",
    "RiskConfig",
]
