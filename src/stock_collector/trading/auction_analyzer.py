"""集合竞价分析模块.

提供集合竞价数据分析功能：
- 分析集合竞价博弈数据
- 判断集合竞价模式（不一般、抢筹、逃逸）
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass
from typing import Any


@dataclass
class AuctionGameResult:
    """集合竞价博弈分析结果."""

    has_data: bool
    total_records: int
    game_records: int
    real_trade: dict[str, Any]
    game_analysis: dict[str, Any] | None
    prediction: dict[str, Any] | None
    error: str | None = None


@dataclass
class AuctionPatternResult:
    """集合竞价模式分析结果."""

    has_data: bool
    pattern: str  # 不一般、抢筹、逃逸
    confidence: str  # 高、中、低
    pattern_scores: dict[str, int]
    max_score: int
    total_records: int
    start_time: str
    end_time: str
    pre_price: float
    start_price: float
    end_price: float
    max_price: float
    min_price: float
    price_change: float
    price_change_pct: float
    price_amplitude: float
    price_amplitude_pct: float
    open_change_pct: float
    total_volume: int
    avg_volume: float
    max_volume: int
    min_volume: int
    price_trend: dict[str, Any]
    volume_trend: dict[str, Any]
    large_volume: dict[str, Any]
    volatility: dict[str, Any]
    error: str | None = None


def analyze_auction_game(
    auction_data: list[dict[str, Any]], pre_price: float
) -> AuctionGameResult:
    """分析集合竞价博弈数据.

    集合竞价中最后一笔才是真实交易，最后一笔前的数据只能代表多空双方博弈。

    Args:
        auction_data: 集合竞价数据列表（9:20:00之后）
        pre_price: 前收盘价

    Returns:
        分析结果
    """
    if not auction_data:
        return AuctionGameResult(
            has_data=False,
            total_records=0,
            game_records=0,
            real_trade={},
            game_analysis=None,
            prediction=None,
            error="无集合竞价数据",
        )

    # 排序
    auction_sorted = sorted(auction_data, key=lambda x: x["time"])
    last_auction = auction_sorted[-1]  # 最后一笔（真实交易）
    game_data = auction_sorted[:-1]  # 之前的博弈数据

    real_trade = {
        "time": last_auction["time"],
        "price": last_auction["price"],
        "volume": last_auction["volume"],
        "open_change_pct": (last_auction["price"] - pre_price) / pre_price * 100,
    }

    if not game_data:
        return AuctionGameResult(
            has_data=True,
            total_records=len(auction_sorted),
            game_records=0,
            real_trade=real_trade,
            game_analysis=None,
            prediction=None,
        )

    # 分析博弈数据
    prices = [d["price"] for d in game_data]
    volumes = [d["volume"] for d in game_data]

    total_volume = sum(volumes)
    avg_volume = total_volume / len(volumes) if volumes else 0

    # 价格趋势
    price_change = prices[-1] - prices[0]
    price_change_pct = (price_change / prices[0] * 100) if prices[0] > 0 else 0

    # 价格变化统计
    price_trend = []
    for i in range(1, len(prices)):
        if prices[i] > prices[i - 1]:
            price_trend.append("up")
        elif prices[i] < prices[i - 1]:
            price_trend.append("down")
        else:
            price_trend.append("stable")

    up_count = price_trend.count("up")
    down_count = price_trend.count("down")
    stable_count = price_trend.count("stable")

    # 博弈强度
    large_volume_count = sum(1 for v in volumes if v >= avg_volume * 2)

    game_analysis = {
        "price_range": {"min": min(prices), "max": max(prices)},
        "avg_price": sum(prices) / len(prices),
        "price_change": price_change,
        "price_change_pct": price_change_pct,
        "total_volume": total_volume,
        "avg_volume": avg_volume,
        "max_volume": max(volumes),
        "price_trend": {
            "up_count": up_count,
            "down_count": down_count,
            "stable_count": stable_count,
            "up_pct": up_count / len(price_trend) * 100 if price_trend else 0,
            "down_pct": down_count / len(price_trend) * 100 if price_trend else 0,
            "stable_pct": stable_count / len(price_trend) * 100 if price_trend else 0,
        },
        "large_volume_count": large_volume_count,
        "large_volume_pct": large_volume_count / len(volumes) * 100 if volumes else 0,
    }

    # 预测当日趋势
    volume_ratio = (
        total_volume / last_auction["volume"] if last_auction["volume"] > 0 else 0
    )

    prediction_score = 0
    prediction_signals = []

    # 价格趋势信号
    if price_change_pct > 0.5:
        prediction_score += 2
        prediction_signals.append("博弈期间价格上涨")
    elif price_change_pct < -0.5:
        prediction_score -= 2
        prediction_signals.append("博弈期间价格下跌")

    # 成交量信号
    if volume_ratio > 10:
        prediction_score += 1
        prediction_signals.append("博弈体量巨大")
    elif volume_ratio < 3:
        prediction_score -= 1
        prediction_signals.append("博弈体量较小")

    # 开盘价信号
    open_change = real_trade["open_change_pct"]
    if open_change > 1:
        prediction_score += 1
        prediction_signals.append("开盘高开")
    elif open_change < -1:
        prediction_score -= 1
        prediction_signals.append("开盘低开")

    # 判断趋势
    if prediction_score >= 2:
        trend = "上涨"
    elif prediction_score <= -2:
        trend = "下跌"
    else:
        trend = "震荡"

    prediction = {
        "score": prediction_score,
        "signals": prediction_signals,
        "trend": trend,
        "volume_ratio": volume_ratio,
        "volume_assessment": (
            "极大"
            if volume_ratio > 20
            else "较大"
            if volume_ratio > 10
            else "中等"
            if volume_ratio > 5
            else "较小"
        ),
    }

    return AuctionGameResult(
        has_data=True,
        total_records=len(auction_sorted),
        game_records=len(game_data),
        real_trade=real_trade,
        game_analysis=game_analysis,
        prediction=prediction,
    )


def analyze_auction_pattern(
    auction_data: list[dict[str, Any]], pre_price: float
) -> AuctionPatternResult:
    """分析集合竞价数据，判断模式（不一般、抢筹、逃逸）.

    Args:
        auction_data: 集合竞价数据列表（9:20:00到9:25:00之间）
        pre_price: 前收盘价

    Returns:
        分析结果
    """
    if not auction_data:
        return AuctionPatternResult(
            has_data=False,
            pattern="不一般",
            confidence="低",
            pattern_scores={},
            max_score=0,
            total_records=0,
            start_time="",
            end_time="",
            pre_price=pre_price,
            start_price=0.0,
            end_price=0.0,
            max_price=0.0,
            min_price=0.0,
            price_change=0.0,
            price_change_pct=0.0,
            price_amplitude=0.0,
            price_amplitude_pct=0.0,
            open_change_pct=0.0,
            total_volume=0,
            avg_volume=0.0,
            max_volume=0,
            min_volume=0,
            price_trend={},
            volume_trend={},
            large_volume={},
            volatility={},
            error="无集合竞价数据",
        )

    # 排序
    auction_sorted = sorted(auction_data, key=lambda x: x["time"])

    # 提取关键数据
    prices = [d["price"] for d in auction_sorted]
    volumes = [d["volume"] for d in auction_sorted]
    times = [d["time"] for d in auction_sorted]

    # 基础统计
    start_price = prices[0]
    end_price = prices[-1]  # 开盘价
    max_price = max(prices)
    min_price = min(prices)

    total_volume = sum(volumes)
    avg_volume = total_volume / len(volumes) if volumes else 0
    max_volume = max(volumes) if volumes else 0
    min_volume = min(volumes) if volumes else 0

    # 关键参数计算
    price_change = end_price - start_price
    price_change_pct = (price_change / start_price * 100) if start_price > 0 else 0

    price_amplitude = max_price - min_price
    price_amplitude_pct = (
        (price_amplitude / start_price * 100) if start_price > 0 else 0
    )

    open_change_pct = ((end_price - pre_price) / pre_price * 100) if pre_price > 0 else 0

    # 价格趋势分析
    price_changes = [prices[i] - prices[i - 1] for i in range(1, len(prices))]
    up_count = sum(1 for x in price_changes if x > 0)
    down_count = sum(1 for x in price_changes if x < 0)
    stable_count = sum(1 for x in price_changes if x == 0)

    up_ratio = up_count / len(price_changes) * 100 if price_changes else 0
    down_ratio = down_count / len(price_changes) * 100 if price_changes else 0

    # 成交量趋势分析
    volume_changes = [volumes[i] - volumes[i - 1] for i in range(1, len(volumes))]
    volume_increase_count = sum(1 for x in volume_changes if x > 0)
    volume_increase_ratio = (
        volume_increase_count / len(volume_changes) * 100 if volume_changes else 0
    )

    # 大单分析
    large_volume_threshold = avg_volume * 2
    large_volume_count = sum(1 for v in volumes if v >= large_volume_threshold)
    large_volume_ratio = large_volume_count / len(volumes) * 100 if volumes else 0

    # 价格波动性分析
    price_std = statistics.stdev(prices) if len(prices) > 1 else 0
    price_cv = (
        (price_std / statistics.mean(prices) * 100)
        if statistics.mean(prices) > 0
        else 0
    )

    # 成交量波动性分析
    volume_std = statistics.stdev(volumes) if len(volumes) > 1 else 0
    volume_cv = (
        (volume_std / statistics.mean(volumes) * 100)
        if statistics.mean(volumes) > 0
        else 0
    )

    # 判断模式
    pattern_scores = {
        "不一般": 0,
        "抢筹": 0,
        "逃逸": 0,
    }

    # 不一般特征：异常活跃、异常波动、博弈激烈
    if price_amplitude_pct > 2.0:
        pattern_scores["不一般"] += 3
    elif price_amplitude_pct > 1.0:
        pattern_scores["不一般"] += 1

    if price_cv > 0.5:
        pattern_scores["不一般"] += 2
    elif price_cv > 0.3:
        pattern_scores["不一般"] += 1

    if volume_cv > 100:
        pattern_scores["不一般"] += 2
    elif volume_cv > 50:
        pattern_scores["不一般"] += 1

    if large_volume_ratio > 20:
        pattern_scores["不一般"] += 2
    elif large_volume_ratio > 10:
        pattern_scores["不一般"] += 1

    if total_volume > avg_volume * len(volumes) * 2:
        pattern_scores["不一般"] += 1

    # 抢筹特征：多头占优，价格上涨，买入意愿强烈
    if price_change_pct > 1.0:
        pattern_scores["抢筹"] += 3
    elif price_change_pct > 0.5:
        pattern_scores["抢筹"] += 2
    elif price_change_pct > 0:
        pattern_scores["抢筹"] += 1

    if open_change_pct > 2.0:
        pattern_scores["抢筹"] += 2
    elif open_change_pct > 1.0:
        pattern_scores["抢筹"] += 1

    if up_ratio > 60:
        pattern_scores["抢筹"] += 2
    elif up_ratio > 40:
        pattern_scores["抢筹"] += 1

    if volume_increase_ratio > 60:
        pattern_scores["抢筹"] += 1

    # 逃逸特征：空头占优，价格下跌，卖出意愿强烈
    if price_change_pct < -1.0:
        pattern_scores["逃逸"] += 3
    elif price_change_pct < -0.5:
        pattern_scores["逃逸"] += 2
    elif price_change_pct < 0:
        pattern_scores["逃逸"] += 1

    if open_change_pct < -2.0:
        pattern_scores["逃逸"] += 2
    elif open_change_pct < -1.0:
        pattern_scores["逃逸"] += 1

    if down_ratio > 60:
        pattern_scores["逃逸"] += 2
    elif down_ratio > 40:
        pattern_scores["逃逸"] += 1

    # 判断最终模式
    max_score = max(pattern_scores.values())
    if max_score == 0:
        pattern = "不一般"  # 默认
        confidence = "低"
    else:
        patterns_with_max_score = [
            k for k, v in pattern_scores.items() if v == max_score
        ]
        pattern = patterns_with_max_score[0]

        # 计算置信度
        total_score = sum(pattern_scores.values())
        confidence_score = max_score / total_score * 100 if total_score > 0 else 0

        if confidence_score > 60:
            confidence = "高"
        elif confidence_score > 40:
            confidence = "中"
        else:
            confidence = "低"

    return AuctionPatternResult(
        has_data=True,
        pattern=pattern,
        confidence=confidence,
        pattern_scores=pattern_scores,
        max_score=max_score,
        total_records=len(auction_sorted),
        start_time=times[0],
        end_time=times[-1],
        pre_price=pre_price,
        start_price=start_price,
        end_price=end_price,
        max_price=max_price,
        min_price=min_price,
        price_change=price_change,
        price_change_pct=price_change_pct,
        price_amplitude=price_amplitude,
        price_amplitude_pct=price_amplitude_pct,
        open_change_pct=open_change_pct,
        total_volume=total_volume,
        avg_volume=avg_volume,
        max_volume=max_volume,
        min_volume=min_volume,
        price_trend={
            "up_count": up_count,
            "down_count": down_count,
            "stable_count": stable_count,
            "up_ratio": up_ratio,
            "down_ratio": down_ratio,
        },
        volume_trend={
            "increase_count": volume_increase_count,
            "increase_ratio": volume_increase_ratio,
        },
        large_volume={
            "count": large_volume_count,
            "ratio": large_volume_ratio,
            "threshold": large_volume_threshold,
        },
        volatility={
            "price_std": price_std,
            "price_cv": price_cv,
            "volume_std": volume_std,
            "volume_cv": volume_cv,
        },
    )

