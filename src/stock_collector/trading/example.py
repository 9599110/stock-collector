"""交易分析模块使用示例."""

from __future__ import annotations

import json
from pathlib import Path

from stock_collector.providers.eastmoney.per_second_trade import (
    fetch_per_second_trade,
)
from stock_collector.core.http_client import HttpClient
from stock_collector.trading import (
    analyze_auction_game,
    analyze_auction_pattern,
    analyze_trading_behavior,
    extract_auction_data,
)


def example_analyze_from_log_file(log_file: str) -> None:
    """从日志文件分析交易行为示例."""
    # 读取日志文件
    with open(log_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    info = data["data"]
    details = info["details"]
    pre_price = info["prePrice"]
    code = info.get("code", "")

    # 1. 提取集合竞价数据（9:20:00到9:25:00）
    auction_data = extract_auction_data(details, "09:20:00", "09:25:00")

    # 2. 分析集合竞价模式
    pattern_result = analyze_auction_pattern(auction_data, pre_price)
    print(f"\n集合竞价模式: {pattern_result.pattern} (置信度: {pattern_result.confidence})")

    # 3. 分析集合竞价博弈
    game_result = analyze_auction_game(auction_data, pre_price)
    if game_result.prediction:
        print(f"当日趋势预测: {game_result.prediction['trend']}")

    # 4. 分析交易行为（需要准备DataFrame）
    # 这里需要从per_second_trade获取数据
    print("\n交易行为分析需要从API获取数据...")


def example_analyze_from_api(sec_id: str, trade_date: str | None = None) -> None:
    """从API获取数据并分析示例."""
    client = HttpClient()

    try:
        # 获取每秒成交数据
        result = fetch_per_second_trade(client, sec_id, trade_date=trade_date)

        if not result["success"]:
            print(f"获取数据失败: {result.get('error')}")
            return

        code = result["code"]
        pre_price = result["pre_price"]
        df = result["data"]

        if df.empty:
            print("数据为空")
            return

        # 分析交易行为
        behavior_result = analyze_trading_behavior(df, pre_price, code)

        print(f"\n股票代码: {behavior_result.code}")
        print(f"主要行为: {behavior_result.main_behavior}")
        print(f"行为评分: {behavior_result.behavior_scores}")

    finally:
        client.close()


if __name__ == "__main__":
    # 示例1: 从日志文件分析
    log_file = Path(__file__).parents[3] / "600977.log"
    if log_file.exists():
        example_analyze_from_log_file(str(log_file))

    # 示例2: 从API分析
    # example_analyze_from_api("1.600977")

