"""日志文件解析工具.

提供股票交易日志文件的解析和数据拆分功能。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def parse_log_file(file_path: str | Path) -> dict[str, Any]:
    """解析股票交易日志文件.

    日志文件格式为JSON，包含股票代码、前收盘价、交易明细等信息。

    Args:
        file_path: 日志文件路径（相对路径或绝对路径）

    Returns:
        解析后的JSON数据字典，包含以下字段：
        - data.code: 股票代码
        - data.prePrice: 前收盘价
        - data.market: 市场代码（0=创业板/科创板，1=主板）
        - data.details: 交易明细列表

    Raises:
        FileNotFoundError: 文件不存在
        ValueError: JSON解析失败
        RuntimeError: 读取文件失败

    Example:
        >>> data = parse_log_file("600977.log")
        >>> code = data['data']['code']
        >>> details = data['data']['details']
    """
    log_path = Path(file_path)
    if not log_path.exists():
        raise FileNotFoundError(f"文件不存在: {file_path}")

    try:
        with open(log_path, "r", encoding="utf-8") as f:
            # 尝试读取第一行作为JSON
            first_line = f.readline().strip()
            if not first_line:
                raise ValueError("文件为空")
            
            # 尝试解析第一行
            try:
                data = json.loads(first_line)
                # 如果第一行解析成功，检查是否还有更多行
                remaining = f.read().strip()
                if remaining:
                    # 如果还有内容，尝试解析最后一行（通常是最新的数据）
                    lines = remaining.split('\n')
                    last_line = lines[-1].strip() if lines else None
                    if last_line:
                        try:
                            # 使用最后一行（最新的数据）覆盖
                            latest_data = json.loads(last_line)
                            # 合并details（如果存在）
                            if 'data' in latest_data and 'details' in latest_data['data']:
                                if 'data' in data and 'details' in data['data']:
                                    # 合并details列表
                                    data['data']['details'].extend(latest_data['data']['details'])
                                else:
                                    data = latest_data
                            else:
                                data = latest_data
                        except json.JSONDecodeError:
                            # 如果最后一行解析失败，使用第一行
                            pass
                return data
            except json.JSONDecodeError:
                # 如果第一行解析失败，尝试读取整个文件
                f.seek(0)
                content = f.read().strip()
                # 尝试按行解析，使用最后一行
                lines = content.split('\n')
                for line in reversed(lines):
                    line = line.strip()
                    if line:
                        try:
                            return json.loads(line)
                        except json.JSONDecodeError:
                            continue
                raise ValueError("无法解析JSON数据")
    except json.JSONDecodeError as e:
        raise ValueError(f"JSON解析失败: {e}") from e
    except Exception as e:
        raise RuntimeError(f"读取文件失败: {e}") from e


def split_auction_and_trading_data(
    details: list[str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """拆分交易明细为集合竞价数据和连续交易数据.

    根据交易类型（trade_type）将交易明细分为两类：
    - trade_type == 4: 集合竞价数据
    - trade_type != 4: 连续交易数据（买入=2，卖出=1）

    Args:
        details: 交易明细列表，每个元素格式为 "时间,价格,成交量,字段3,交易类型"
            例如: "09:30:01,15.25,100,0,2" 表示 09:30:01 时刻，价格15.25，成交量100手，买入

    Returns:
        (auction_data, trading_data) 元组：
        - auction_data: 集合竞价数据列表，每个元素包含：
            - time: 时间字符串（HH:MM:SS）
            - price: 价格（float）
            - volume: 成交量（int）
            - field3: 字段3（int）
            - trade_type: 交易类型（int，值为4）
        - trading_data: 连续交易数据列表，每个元素包含：
            - time: 时间字符串（HH:MM:SS）
            - price: 价格（float）
            - volume: 成交量（int）
            - field3: 字段3（int）
            - trade_type: 交易类型（int，1=卖出，2=买入）

    Example:
        >>> data = parse_log_file("600977.log")
        >>> details = data['data']['details']
        >>> auction_data, trading_data = split_auction_and_trading_data(details)
        >>> print(f"集合竞价记录数: {len(auction_data)}")
        >>> print(f"连续交易记录数: {len(trading_data)}")
    """
    auction_data: list[dict[str, Any]] = []
    trading_data: list[dict[str, Any]] = []

    for detail in details:
        if not detail or not isinstance(detail, str):
            continue

        parts = detail.split(",")
        if len(parts) < 5:
            continue

        try:
            time_str = parts[0].strip()
            price = float(parts[1].strip())
            volume = int(parts[2].strip())
            field3 = int(parts[3].strip())
            trade_type = int(parts[4].strip())

            record: dict[str, Any] = {
                "time": time_str,
                "price": price,
                "volume": volume,
                "field3": field3,
                "trade_type": trade_type,
            }

            if trade_type == 4:  # 集合竞价
                auction_data.append(record)
            else:  # 连续交易
                trading_data.append(record)
        except (ValueError, IndexError):
            # 跳过无法解析的记录
            continue

    return auction_data, trading_data

