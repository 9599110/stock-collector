"""交易分析工具函数."""

from __future__ import annotations

from typing import Any

import pandas as pd


def extract_auction_data(
    details: list[str], start_time: str = "09:20:00", end_time: str = "09:25:00"
) -> list[dict[str, Any]]:
    """从交易明细中提取集合竞价数据.

    Args:
        details: 交易明细列表，每个元素格式为 "时间,价格,成交量,字段3,字段4"
        start_time: 开始时间（默认09:20:00）
        end_time: 结束时间（默认09:25:00）

    Returns:
        集合竞价数据列表
    """
    auction_data = []

    for item in details:
        parts = item.split(",")
        if len(parts) >= 5:
            time_str = parts[0].strip()
            trade_type = int(parts[4].strip())

            if trade_type == 4:  # 集合竞价
                # 解析时间
                hour = int(time_str.split(":")[0])
                minute = int(time_str.split(":")[1])
                second = int(time_str.split(":")[2])

                # 解析开始和结束时间
                start_hour, start_minute, start_second = map(
                    int, start_time.split(":")
                )
                end_hour, end_minute, end_second = map(int, end_time.split(":"))

                # 判断是否在时间范围内
                current_seconds = hour * 3600 + minute * 60 + second
                start_seconds = start_hour * 3600 + start_minute * 60 + start_second
                end_seconds = end_hour * 3600 + end_minute * 60 + end_second

                if start_seconds <= current_seconds < end_seconds:
                    auction_data.append({
                        "time": time_str,
                        "price": float(parts[1].strip()),
                        "volume": int(parts[2].strip()),
                        "field3": int(parts[3].strip()),
                        "trade_type": trade_type,
                    })

    return auction_data


def extract_trading_data(
    details: list[str], exclude_auction_before_920: bool = True
) -> list[dict[str, Any]]:
    """从交易明细中提取交易数据（排除集合竞价或只保留9:20后的集合竞价）.

    Args:
        details: 交易明细列表
        exclude_auction_before_920: 是否排除9:20:00之前的集合竞价数据

    Returns:
        交易数据列表
    """
    trading_data = []

    for item in details:
        parts = item.split(",")
        if len(parts) >= 5:
            time_str = parts[0].strip()
            trade_type = int(parts[4].strip())

            # 处理集合竞价数据
            if trade_type == 4:
                if exclude_auction_before_920:
                    hour = int(time_str.split(":")[0])
                    minute = int(time_str.split(":")[1])
                    second = int(time_str.split(":")[2])

                    # 只保留9:20:00之后的集合竞价数据（最后一笔作为开盘价）
                    if hour == 9 and (minute < 20 or (minute == 20 and second == 0)):
                        continue  # 跳过9:20:00之前的集合竞价数据

                # 只保留最后一笔集合竞价（开盘价）
                # 这里需要外部调用者处理，只保留最后一笔
                trading_data.append({
                    "time": time_str,
                    "price": float(parts[1].strip()),
                    "volume": int(parts[2].strip()),
                    "field3": int(parts[3].strip()),
                    "trade_type": trade_type,
                })
            else:
                # 非集合竞价数据直接添加
                trading_data.append({
                    "time": time_str,
                    "price": float(parts[1].strip()),
                    "volume": int(parts[2].strip()),
                    "field3": int(parts[3].strip()),
                    "trade_type": trade_type,
                })

    return trading_data


def prepare_trading_dataframe(
    trading_data: list[dict[str, Any]], trade_date: str
) -> pd.DataFrame:
    """准备交易数据DataFrame.

    Args:
        trading_data: 交易数据列表
        trade_date: 交易日期（YYYY-MM-DD格式）

    Returns:
        包含datetime, price, volume, trade_type列的DataFrame
    """
    if not trading_data:
        return pd.DataFrame(columns=["datetime", "price", "volume", "trade_type"])

    df = pd.DataFrame(trading_data)

    # 添加datetime列
    df["datetime"] = pd.to_datetime(
        trade_date + " " + df["time"],
        format="%Y-%m-%d %H:%M:%S",
        errors="coerce",
    )

    # 重命名列
    df = df.rename(columns={"price": "price", "volume": "volume", "trade_type": "trade_type"})

    # 选择需要的列
    df = df[["datetime", "price", "volume", "trade_type"]]

    # 删除无效的日期时间行
    df = df.dropna(subset=["datetime"])

    # 按时间排序
    df = df.sort_values("datetime")

    return df

