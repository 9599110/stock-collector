"""分析集合竞价博弈数据，预测当日趋势.

集合竞价中最后一笔才是真实交易，最后一笔前的数据只能代表多空双方博弈。
根据博弈体量评估竞价预测当日趋势。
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



def analyze_auction_game(auction_data: list[dict[str, Any]], pre_price: float) -> dict[str, Any]:
    """分析集合竞价博弈数据.
    
    Args:
        auction_data: 集合竞价数据列表（9:20:00之后）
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
    last_auction = auction_sorted[-1]  # 最后一笔（真实交易）
    game_data = auction_sorted[:-1]  # 之前的博弈数据
    
    result = {
        "has_data": True,
        "total_records": len(auction_sorted),
        "game_records": len(game_data),
        "real_trade": {
            "time": last_auction["time"],
            "price": last_auction["price"],
            "volume": last_auction["volume"],
            "open_change_pct": (last_auction["price"] - pre_price) / pre_price * 100,
        },
    }
    
    if not game_data:
        result["game_analysis"] = None
        result["prediction"] = None
        return result
    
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
    
    result["game_analysis"] = {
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
    volume_ratio = total_volume / last_auction["volume"] if last_auction["volume"] > 0 else 0
    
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
    open_change = result["real_trade"]["open_change_pct"]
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
    
    result["prediction"] = {
        "score": prediction_score,
        "signals": prediction_signals,
        "trend": trend,
        "volume_ratio": volume_ratio,
        "volume_assessment": (
            "极大" if volume_ratio > 20
            else "较大" if volume_ratio > 10
            else "中等" if volume_ratio > 5
            else "较小"
        ),
    }
    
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
    
    # 提取集合竞价数据（9:20:00之后）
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
                
                # 只保留9:20:00之后的集合竞价数据
                if hour == 9 and (minute < 20 or (minute == 20 and second == 0)):
                    continue
                
                auction_data.append({
                    "time": time_str,
                    "price": float(parts[1]),
                    "volume": int(parts[2]),
                    "field3": int(parts[3]),
                    "trade_type": trade_type,
                })
    
    # 分析
    result = analyze_auction_game(auction_data, pre_price)
    
    # 输出结果
    print("=" * 80)
    print("集合竞价博弈分析")
    print("=" * 80)
    
    if not result["has_data"]:
        print(f"错误: {result.get('error', '未知错误')}")
        return
    
    print(f"\n数据概览:")
    print(f"  总记录数: {result['total_records']}")
    print(f"  博弈数据记录数: {result['game_records']}")
    print(f"  真实交易记录数: 1（最后一笔）")
    
    real_trade = result["real_trade"]
    print(f"\n真实交易（开盘价）:")
    print(f"  时间: {real_trade['time']}")
    print(f"  价格: {real_trade['price']:.2f} 元")
    print(f"  成交量: {real_trade['volume']:,} 手")
    print(f"  前收盘价: {pre_price:.2f} 元")
    print(f"  开盘涨幅: {real_trade['open_change_pct']:+.2f}%")
    
    if result["game_analysis"]:
        game = result["game_analysis"]
        print(f"\n博弈数据分析:")
        print(f"  价格范围: {game['price_range']['min']:.2f} - {game['price_range']['max']:.2f} 元")
        print(f"  平均价格: {game['avg_price']:.2f} 元")
        print(f"  价格变化: {game['price_change']:+.2f} 元 ({game['price_change_pct']:+.2f}%)")
        print(f"  总成交量: {game['total_volume']:,} 手")
        print(f"  平均成交量: {game['avg_volume']:.2f} 手")
        print(f"  最大单笔成交量: {game['max_volume']:,} 手")
        
        trend = game["price_trend"]
        print(f"\n  价格变化统计:")
        print(f"    上涨: {trend['up_count']} 次 ({trend['up_pct']:.1f}%)")
        print(f"    下跌: {trend['down_count']} 次 ({trend['down_pct']:.1f}%)")
        print(f"    持平: {trend['stable_count']} 次 ({trend['stable_pct']:.1f}%)")
        
        print(f"\n  博弈强度:")
        print(f"    大单数量: {game['large_volume_count']} ({game['large_volume_pct']:.1f}%)")
        
        if result["prediction"]:
            pred = result["prediction"]
            print(f"\n" + "=" * 80)
            print("当日趋势预测")
            print("=" * 80)
            print(f"\n预测评分: {pred['score']:+d} 分")
            print(f"预测信号: {', '.join(pred['signals'])}")
            print(f"博弈体量: {pred['volume_ratio']:.2f}倍 ({pred['volume_assessment']})")
            print(f"\n→ 预测：当日可能{pred['trend']}")
            
            if pred['volume_ratio'] > 20:
                print(f"  → 博弈体量极大，多空双方激烈博弈，当日波动可能较大")
            elif pred['volume_ratio'] > 10:
                print(f"  → 博弈体量较大，多空双方有一定博弈，当日可能有明显趋势")
            elif pred['volume_ratio'] > 5:
                print(f"  → 博弈体量中等，多空双方博弈一般，当日可能震荡")
            else:
                print(f"  → 博弈体量较小，多空双方博弈不激烈，当日可能平淡")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="分析集合竞价博弈数据，预测当日趋势")
    parser.add_argument("log_file", help="日志文件路径")
    
    args = parser.parse_args()
    analyze_log_file(args.log_file)

