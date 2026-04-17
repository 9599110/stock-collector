"""分析集合竞价数据，判断是不一般、抢筹还是逃逸.

分析9:20:00到9:25:00之间的集合竞价数据，根据价格变化、成交量、波动幅度等
关键参数判断集合竞价模式。

三种模式：
- 不一般：异常活跃、异常波动、博弈激烈
- 抢筹：多头占优，价格上涨，买入意愿强烈
- 逃逸：空头占优，价格下跌，卖出意愿强烈
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

# 添加项目路径

# 设置项目路径（使用统一工具函数）
from stock_collector.utils.script_utils import setup_project_path
setup_project_path()



def analyze_auction_pattern(
    auction_data: list[dict[str, Any]], pre_price: float
) -> dict[str, Any]:
    """分析集合竞价数据，判断模式.
    
    Args:
        auction_data: 集合竞价数据列表（9:20:00到9:25:00之间）
        pre_price: 前收盘价
    
    Returns:
        包含分析结果的字典
    """
    if not auction_data:
        return {
            "has_data": False,
            "error": "无集合竞价数据",
        }
    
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
    price_amplitude_pct = (price_amplitude / start_price * 100) if start_price > 0 else 0
    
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
    
    # 价格波动性分析（标准差）
    import statistics
    
    price_std = statistics.stdev(prices) if len(prices) > 1 else 0
    price_cv = (price_std / statistics.mean(prices) * 100) if statistics.mean(prices) > 0 else 0
    
    # 成交量波动性分析
    volume_std = statistics.stdev(volumes) if len(volumes) > 1 else 0
    volume_cv = (
        volume_std / statistics.mean(volumes) * 100 if statistics.mean(volumes) > 0 else 0
    )
    
    # 构建结果
    result = {
        "has_data": True,
        "total_records": len(auction_sorted),
        "start_time": times[0],
        "end_time": times[-1],
        "pre_price": pre_price,
        "start_price": start_price,
        "end_price": end_price,
        "max_price": max_price,
        "min_price": min_price,
        "price_change": price_change,
        "price_change_pct": price_change_pct,
        "price_amplitude": price_amplitude,
        "price_amplitude_pct": price_amplitude_pct,
        "open_change_pct": open_change_pct,
        "total_volume": total_volume,
        "avg_volume": avg_volume,
        "max_volume": max_volume,
        "min_volume": min_volume,
        "price_trend": {
            "up_count": up_count,
            "down_count": down_count,
            "stable_count": stable_count,
            "up_ratio": up_ratio,
            "down_ratio": down_ratio,
        },
        "volume_trend": {
            "increase_count": volume_increase_count,
            "increase_ratio": volume_increase_ratio,
        },
        "large_volume": {
            "count": large_volume_count,
            "ratio": large_volume_ratio,
            "threshold": large_volume_threshold,
        },
        "volatility": {
            "price_std": price_std,
            "price_cv": price_cv,
            "volume_std": volume_std,
            "volume_cv": volume_cv,
        },
    }
    
    # 判断模式
    pattern_scores = {
        "不一般": 0,
        "抢筹": 0,
        "逃逸": 0,
    }
    
    # 不一般特征：异常活跃、异常波动、博弈激烈
    if price_amplitude_pct > 2.0:  # 价格波动幅度大
        pattern_scores["不一般"] += 3
    elif price_amplitude_pct > 1.0:
        pattern_scores["不一般"] += 1
    
    if price_cv > 0.5:  # 价格波动性大
        pattern_scores["不一般"] += 2
    elif price_cv > 0.3:
        pattern_scores["不一般"] += 1
    
    if volume_cv > 100:  # 成交量波动性大
        pattern_scores["不一般"] += 2
    elif volume_cv > 50:
        pattern_scores["不一般"] += 1
    
    if large_volume_ratio > 20:  # 大单占比高
        pattern_scores["不一般"] += 2
    elif large_volume_ratio > 10:
        pattern_scores["不一般"] += 1
    
    if total_volume > avg_volume * len(volumes) * 2:  # 总成交量异常大
        pattern_scores["不一般"] += 1
    
    # 抢筹特征：多头占优，价格上涨，买入意愿强烈
    if price_change_pct > 1.0:  # 价格上涨明显
        pattern_scores["抢筹"] += 3
    elif price_change_pct > 0.5:
        pattern_scores["抢筹"] += 2
    elif price_change_pct > 0:
        pattern_scores["抢筹"] += 1
    
    if open_change_pct > 2.0:  # 开盘高开
        pattern_scores["抢筹"] += 2
    elif open_change_pct > 1.0:
        pattern_scores["抢筹"] += 1
    
    if up_ratio > 60:  # 上涨次数占比高
        pattern_scores["抢筹"] += 2
    elif up_ratio > 40:
        pattern_scores["抢筹"] += 1
    
    if volume_increase_ratio > 60:  # 成交量增加趋势
        pattern_scores["抢筹"] += 1
    
    # 逃逸特征：空头占优，价格下跌，卖出意愿强烈
    if price_change_pct < -1.0:  # 价格下跌明显
        pattern_scores["逃逸"] += 3
    elif price_change_pct < -0.5:
        pattern_scores["逃逸"] += 2
    elif price_change_pct < 0:
        pattern_scores["逃逸"] += 1
    
    if open_change_pct < -2.0:  # 开盘低开
        pattern_scores["逃逸"] += 2
    elif open_change_pct < -1.0:
        pattern_scores["逃逸"] += 1
    
    if down_ratio > 60:  # 下跌次数占比高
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
    
    result["pattern"] = pattern
    result["confidence"] = confidence
    result["pattern_scores"] = pattern_scores
    result["max_score"] = max_score
    
    return result


def analyze_log_file(log_file: str) -> None:
    """分析日志文件中的集合竞价数据.
    
    Args:
        log_file: 日志文件路径
    """
    with open(log_file, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    info = data["data"]
    details = info["details"]
    pre_price = info["prePrice"]
    stock_code = info.get("code", "未知")
    
    # 提取9:20:00到9:25:00之间的集合竞价数据
    auction_data = []
    for item in details:
        parts = item.split(",")
        if len(parts) >= 5:
            time_str = parts[0]
            trade_type = int(parts[4])
            
            if trade_type == 4:  # 集合竞价
                hour = int(time_str.split(":")[0])
                minute = int(time_str.split(":")[1])
                second = int(time_str.split(":")[2])
                
                # 只保留9:20:00到9:25:00之间的数据
                if hour == 9:
                    if minute < 20:
                        continue
                    elif minute == 20 and second == 0:
                        continue
                    elif minute >= 25:
                        continue
                
                auction_data.append({
                    "time": time_str,
                    "price": float(parts[1]),
                    "volume": int(parts[2]),
                    "field3": int(parts[3]),
                    "trade_type": trade_type,
                })
    
    # 分析
    result = analyze_auction_pattern(auction_data, pre_price)
    
    # 输出结果
    print("=" * 80)
    print(f"集合竞价模式分析 - {stock_code}")
    print("=" * 80)
    
    if not result["has_data"]:
        print(f"错误: {result.get('error', '未知错误')}")
        return
    
    print(f"\n数据概览:")
    print(f"  股票代码: {stock_code}")
    print(f"  前收盘价: {result['pre_price']:.2f} 元")
    print(f"  时间范围: {result['start_time']} - {result['end_time']}")
    print(f"  记录数: {result['total_records']}")
    
    print(f"\n价格分析:")
    print(f"  起始价格: {result['start_price']:.2f} 元")
    print(f"  开盘价格: {result['end_price']:.2f} 元")
    print(f"  最高价格: {result['max_price']:.2f} 元")
    print(f"  最低价格: {result['min_price']:.2f} 元")
    print(f"  价格变化: {result['price_change']:+.2f} 元 ({result['price_change_pct']:+.2f}%)")
    print(f"  价格波动幅度: {result['price_amplitude']:.2f} 元 ({result['price_amplitude_pct']:.2f}%)")
    print(f"  开盘涨幅: {result['open_change_pct']:+.2f}%")
    
    print(f"\n成交量分析:")
    print(f"  总成交量: {result['total_volume']:,} 手")
    print(f"  平均成交量: {result['avg_volume']:.2f} 手")
    print(f"  最大单笔: {result['max_volume']:,} 手")
    print(f"  最小单笔: {result['min_volume']:,} 手")
    
    trend = result["price_trend"]
    print(f"\n价格趋势:")
    print(f"  上涨: {trend['up_count']} 次 ({trend['up_ratio']:.1f}%)")
    print(f"  下跌: {trend['down_count']} 次 ({trend['down_ratio']:.1f}%)")
    print(f"  持平: {trend['stable_count']} 次")
    
    vol_trend = result["volume_trend"]
    print(f"\n成交量趋势:")
    print(f"  成交量增加: {vol_trend['increase_count']} 次 ({vol_trend['increase_ratio']:.1f}%)")
    
    large = result["large_volume"]
    print(f"\n大单分析:")
    print(f"  大单数量: {large['count']} ({large['ratio']:.1f}%)")
    print(f"  大单阈值: {large['threshold']:.2f} 手")
    
    vol = result["volatility"]
    print(f"\n波动性分析:")
    print(f"  价格标准差: {vol['price_std']:.4f}")
    print(f"  价格变异系数: {vol['price_cv']:.2f}%")
    print(f"  成交量标准差: {vol['volume_std']:.2f}")
    print(f"  成交量变异系数: {vol['volume_cv']:.2f}%")
    
    print(f"\n" + "=" * 80)
    print("模式判断")
    print("=" * 80)
    
    print(f"\n评分结果:")
    for pattern, score in result["pattern_scores"].items():
        print(f"  {pattern}: {score} 分")
    
    print(f"\n→ 判断结果: {result['pattern']}")
    print(f"→ 置信度: {result['confidence']}")
    
    # 详细说明
    print(f"\n判断依据:")
    vol = result["volatility"]
    if result["pattern"] == "不一般":
        reasons = []
        if result["price_amplitude_pct"] > 1.5:
            reasons.append(f"价格波动幅度较大({result['price_amplitude_pct']:.2f}%)")
        if vol["price_cv"] > 0.3:
            reasons.append(f"价格波动性较大({vol['price_cv']:.2f}%)")
        if vol["volume_cv"] > 50:
            reasons.append(f"成交量波动性大({vol['volume_cv']:.2f}%)")
        if large["ratio"] > 10:
            reasons.append(f"大单占比较高({large['ratio']:.1f}%)")
        if result["total_volume"] > result["avg_volume"] * result["total_records"] * 1.5:
            reasons.append(f"总成交量异常大({result['total_volume']:,}手)")
        print(f"  {'; '.join(reasons) if reasons else '无明显异常特征'}")
    
    elif result["pattern"] == "抢筹":
        reasons = []
        if result["price_change_pct"] > 0.3:
            reasons.append(f"价格上涨({result['price_change_pct']:+.2f}%)")
        if result["open_change_pct"] > 0.5:
            reasons.append(f"开盘高开({result['open_change_pct']:+.2f}%)")
        if trend["up_ratio"] > 30:
            reasons.append(f"上涨次数占比高({trend['up_ratio']:.1f}%)")
        if vol_trend["increase_ratio"] > 50:
            reasons.append(f"成交量增加趋势明显({vol_trend['increase_ratio']:.1f}%)")
        print(f"  {'; '.join(reasons) if reasons else '无明显抢筹特征'}")
    
    elif result["pattern"] == "逃逸":
        reasons = []
        if result["price_change_pct"] < -0.3:
            reasons.append(f"价格下跌({result['price_change_pct']:+.2f}%)")
        if result["open_change_pct"] < -0.5:
            reasons.append(f"开盘低开({result['open_change_pct']:+.2f}%)")
        if trend["down_ratio"] > 30:
            reasons.append(f"下跌次数占比高({trend['down_ratio']:.1f}%)")
        if result["end_price"] < result["start_price"] * 0.98:
            reasons.append(f"价格明显下跌({result['price_change_pct']:+.2f}%)")
        print(f"  {'; '.join(reasons) if reasons else '无明显逃逸特征'}")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(
        description="分析集合竞价数据，判断是不一般、抢筹还是逃逸"
    )
    parser.add_argument("log_file", help="日志文件路径")
    
    args = parser.parse_args()
    analyze_log_file(args.log_file)

