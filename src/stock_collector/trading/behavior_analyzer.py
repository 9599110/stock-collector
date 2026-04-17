"""交易行为分析模块.

提供交易行为分析功能：
- 分析对倒、出货、吸筹等交易行为
- 分析价格与成交量的关系
- 判断主力操作特征
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd


@dataclass
class TradingBehaviorResult:
    """交易行为分析结果."""

    # 基础信息
    code: str
    pre_price: float
    open_price: float
    close_price: float
    price_change_pct: float

    # 成交量统计
    total_volume: int
    avg_volume: float
    median_volume: float

    # 买入卖出对比
    buy_volume: int
    sell_volume: int
    net_buy_volume: int

    # 大单分析
    large_buy_volume: int
    large_sell_volume: int
    large_volume_ratio: float

    # 价格与成交量关系
    price_up_volume: int
    price_down_volume: int
    price_stable_volume: int

    # 对倒特征
    stable_price_large_volume_count: int

    # 行为判断
    behaviors: list[str]  # 对倒、出货、吸筹
    main_behavior: str
    behavior_scores: dict[str, int]


def analyze_trading_behavior(
    df: pd.DataFrame, pre_price: float, code: str = ""
) -> TradingBehaviorResult:
    """分析交易行为（对倒、出货、吸筹）.

    Args:
        df: 交易数据DataFrame，包含以下列：
            - datetime: 成交时间
            - price: 成交价格
            - volume: 成交数量（手）
            - trade_type: 交易类型（1=卖出，2=买入，4=集合竞价）
        pre_price: 前收盘价
        code: 股票代码

    Returns:
        分析结果
    """
    if df.empty:
        return TradingBehaviorResult(
            code=code,
            pre_price=pre_price,
            open_price=0.0,
            close_price=0.0,
            price_change_pct=0.0,
            total_volume=0,
            avg_volume=0.0,
            median_volume=0.0,
            buy_volume=0,
            sell_volume=0,
            net_buy_volume=0,
            large_buy_volume=0,
            large_sell_volume=0,
            large_volume_ratio=0.0,
            price_up_volume=0,
            price_down_volume=0,
            price_stable_volume=0,
            stable_price_large_volume_count=0,
            behaviors=[],
            main_behavior="正常交易",
            behavior_scores={},
        )

    # 计算价格变化
    df = df.sort_values("datetime")
    df["price_change"] = df["price"].diff()

    open_price = df["price"].iloc[0]
    close_price = df["price"].iloc[-1]
    price_change_pct = ((close_price - open_price) / open_price * 100) if open_price > 0 else 0

    # 成交量统计
    total_volume = df["volume"].sum()
    avg_volume = df["volume"].mean()
    median_volume = df["volume"].median()

    # 买入卖出分析
    buy_trades = df[df["trade_type"] == 2]  # 买入
    sell_trades = df[df["trade_type"] == 1]  # 卖出

    buy_volume = buy_trades["volume"].sum()
    sell_volume = sell_trades["volume"].sum()
    net_buy_volume = buy_volume - sell_volume

    # 大单分析
    large_volume_threshold = avg_volume * 2
    large_buy = buy_trades[buy_trades["volume"] >= large_volume_threshold]
    large_sell = sell_trades[sell_trades["volume"] >= large_volume_threshold]

    large_buy_volume = large_buy["volume"].sum()
    large_sell_volume = large_sell["volume"].sum()
    large_volume_ratio = (
        (large_buy["volume"].sum() + large_sell["volume"].sum()) / total_volume * 100
        if total_volume > 0
        else 0
    )

    # 价格与成交量关系
    price_up = df[df["price_change"] > 0]
    price_down = df[df["price_change"] < 0]
    price_stable = df[df["price_change"] == 0]

    price_up_volume = price_up["volume"].sum()
    price_down_volume = price_down["volume"].sum()
    price_stable_volume = price_stable["volume"].sum()

    # 对倒特征检测
    stable_price_large_volume = df[
        (df["price_change"] == 0) & (df["volume"] >= avg_volume * 3)
    ]
    stable_price_large_volume_count = len(stable_price_large_volume)

    # 行为评分
    behavior_scores = {"对倒": 0, "出货": 0, "吸筹": 0}

    # 对倒评分
    if stable_price_large_volume_count > 50:
        behavior_scores["对倒"] += 3
    elif stable_price_large_volume_count > 20:
        behavior_scores["对倒"] += 1

    # 出货评分
    if price_change_pct < -2:
        behavior_scores["出货"] += 2
    if price_down_volume > price_up_volume * 1.2:
        behavior_scores["出货"] += 2
    if sell_volume > buy_volume * 1.1:
        behavior_scores["出货"] += 1
    if large_sell_volume > large_buy_volume * 1.2:
        behavior_scores["出货"] += 1

    # 吸筹评分
    if price_change_pct > 2:
        behavior_scores["吸筹"] += 2
    if price_up_volume > price_down_volume * 1.2:
        behavior_scores["吸筹"] += 2
    if buy_volume > sell_volume * 1.1:
        behavior_scores["吸筹"] += 1
    if large_buy_volume > large_sell_volume * 1.2:
        behavior_scores["吸筹"] += 1

    # 判断主要行为
    max_score = max(behavior_scores.values())
    behaviors = [k for k, v in behavior_scores.items() if v > 0]
    main_behaviors = [k for k, v in behavior_scores.items() if v == max_score and v > 0]

    main_behavior = (
        ", ".join(main_behaviors) if main_behaviors else "正常交易"
    )

    return TradingBehaviorResult(
        code=code,
        pre_price=pre_price,
        open_price=open_price,
        close_price=close_price,
        price_change_pct=price_change_pct,
        total_volume=int(total_volume),
        avg_volume=avg_volume,
        median_volume=median_volume,
        buy_volume=int(buy_volume),
        sell_volume=int(sell_volume),
        net_buy_volume=int(net_buy_volume),
        large_buy_volume=int(large_buy_volume),
        large_sell_volume=int(large_sell_volume),
        large_volume_ratio=large_volume_ratio,
        price_up_volume=int(price_up_volume),
        price_down_volume=int(price_down_volume),
        price_stable_volume=int(price_stable_volume),
        stable_price_large_volume_count=stable_price_large_volume_count,
        behaviors=behaviors,
        main_behavior=main_behavior,
        behavior_scores=behavior_scores,
    )

