"""东方财富-个股阶段涨幅获取

获取个股在指定时间段内的涨幅百分比
"""

from __future__ import annotations

import logging
from typing import Optional

import pandas as pd

from ....core.http_client import HttpClient
from ....utils.Logger import get_logger
from ..utils import (
    convert_stock_code_to_market_code,
    create_http_client_if_needed,
    get_use_proxy_from_config,
)
from .kline_technical_indicators import fetch_kline_data

logger = get_logger(__name__, level=logging.ERROR)


def fetch_stock_period_change(
    code: str,
    days: int = 15,
    client: Optional[HttpClient] = None,
    use_proxy: Optional[bool] = None,
) -> Optional[float]:
    """获取个股在指定天数内的涨幅百分比.
    
    Args:
        code: 股票代码，例如 "600232" 或 "002905"
        days: 天数，默认15（近15日）
        client: HttpClient实例，如果为None则创建一个默认实例
        use_proxy: 是否使用代理，如果为None则从配置读取
        
    Returns:
        涨幅百分比（浮点数），例如 5.23 表示上涨5.23%，-3.45 表示下跌3.45%
        如果获取失败返回 None
        
    示例:
        >>> change = fetch_stock_period_change("600232", days=15)
        >>> print(f"近15日涨幅: {change:.2f}%")
    """
    # 从配置读取默认值
    use_proxy = get_use_proxy_from_config(use_proxy)
    client, close_client = create_http_client_if_needed(client, use_proxy)
    
    try:
        # 获取K线数据，需要至少days+5天的数据（考虑周末和节假日）
        kline_df = fetch_kline_data(
            code=code,
            period="day",
            klt=101,  # 日K
            count=days + 10,  # 多获取一些数据，确保有足够的历史数据
            client=client,
            use_proxy=use_proxy,
        )
        
        if kline_df.empty:
            logger.warning(f"未获取到股票 {code} 的K线数据")
            return None
        
        # 确保数据按日期排序（从旧到新）
        if "日期" in kline_df.columns:
            kline_df = kline_df.sort_values("日期").reset_index(drop=True)
        
        # 获取最新收盘价（最后一条记录）
        if len(kline_df) == 0:
            logger.warning(f"股票 {code} 的K线数据为空")
            return None
        
        latest_close = kline_df.iloc[-1]["收盘"]
        
        # 获取days天前的收盘价
        # 由于K线数据可能不包含所有交易日（周末、节假日），
        # 我们需要找到至少days个交易日前的数据
        if len(kline_df) < days:
            # 如果数据不足days条，使用最早的数据
            logger.warning(
                f"股票 {code} 的K线数据不足 {days} 条，"
                f"实际只有 {len(kline_df)} 条，使用最早的数据计算"
            )
            earliest_close = kline_df.iloc[0]["收盘"]
        else:
            # 使用倒数第days条数据（即days个交易日前的收盘价）
            earliest_close = kline_df.iloc[-days]["收盘"]
        
        # 计算涨幅百分比
        if earliest_close == 0:
            logger.warning(f"股票 {code} 的起始收盘价为0，无法计算涨幅")
            return None
        
        change_percent = ((latest_close - earliest_close) / earliest_close) * 100
        
        logger.debug(
            f"股票 {code} 近{days}日涨幅: {change_percent:.2f}%, "
            f"起始价: {earliest_close:.2f}, 最新价: {latest_close:.2f}"
        )
        
        return round(change_percent, 2)
        
    except Exception as e:
        logger.error(f"获取股票 {code} 近{days}日涨幅失败: {e}", exc_info=True)
        return None
        
    finally:
        if close_client and client:
            client.close()


def fetch_stock_15day_change(
    code: str,
    client: Optional[HttpClient] = None,
    use_proxy: Optional[bool] = None,
) -> Optional[float]:
    """获取个股近15日涨幅百分比（便捷函数）.
    
    Args:
        code: 股票代码，例如 "600232" 或 "002905"
        client: HttpClient实例，如果为None则创建一个默认实例
        use_proxy: 是否使用代理，如果为None则从配置读取
        
    Returns:
        涨幅百分比（浮点数），例如 5.23 表示上涨5.23%，-3.45 表示下跌3.45%
        如果获取失败返回 None
    """
    return fetch_stock_period_change(code, days=15, client=client, use_proxy=use_proxy)


def fetch_stock_period_high_low_change(
    code: str,
    days: int = 18,
    client: Optional[HttpClient] = None,
    use_proxy: Optional[bool] = None,
) -> Optional[float]:
    """获取个股在指定天数内最低点到最高点的涨幅差.
    
    Args:
        code: 股票代码，例如 "600232" 或 "002905"
        days: 天数，默认18（近18日）
        client: HttpClient实例，如果为None则创建一个默认实例
        use_proxy: 是否使用代理，如果为None则从配置读取
        
    Returns:
        涨幅差百分比（浮点数），例如 15.23 表示最低点到最高点涨幅15.23%
        如果获取失败返回 None
        
    示例:
        >>> change = fetch_stock_period_high_low_change("600232", days=18)
        >>> print(f"近18日最低到最高涨幅差: {change:.2f}%")
    """
    # 从配置读取默认值
    use_proxy = get_use_proxy_from_config(use_proxy)
    client, close_client = create_http_client_if_needed(client, use_proxy)
    
    try:
        # 获取K线数据，需要至少days+5天的数据（考虑周末和节假日）
        kline_df = fetch_kline_data(
            code=code,
            period="day",
            klt=101,  # 日K
            count=days + 10,  # 多获取一些数据，确保有足够的历史数据
            client=client,
            use_proxy=use_proxy,
        )
        
        if kline_df.empty:
            logger.warning(f"未获取到股票 {code} 的K线数据")
            return None
        
        # 确保数据按日期排序（从旧到新）
        if "日期" in kline_df.columns:
            kline_df = kline_df.sort_values("日期").reset_index(drop=True)
        
        if len(kline_df) == 0:
            logger.warning(f"股票 {code} 的K线数据为空")
            return None
        
        # 获取最近days天的数据
        if len(kline_df) < days:
            # 如果数据不足days条，使用所有数据
            logger.warning(
                f"股票 {code} 的K线数据不足 {days} 条，"
                f"实际只有 {len(kline_df)} 条，使用所有数据计算"
            )
            period_data = kline_df
        else:
            # 使用最近days条数据
            period_data = kline_df.iloc[-days:]
        
        # 找到最低价和最高价
        lowest_price = period_data["最低"].min()
        highest_price = period_data["最高"].max()
        
        # 计算涨幅差百分比
        if lowest_price == 0:
            logger.warning(f"股票 {code} 的最低价为0，无法计算涨幅差")
            return None
        
        change_percent = ((highest_price - lowest_price) / lowest_price) * 100
        
        logger.debug(
            f"股票 {code} 近{days}日最低到最高涨幅差: {change_percent:.2f}%, "
            f"最低价: {lowest_price:.2f}, 最高价: {highest_price:.2f}"
        )
        
        return round(change_percent, 2)
        
    except Exception as e:
        logger.error(f"获取股票 {code} 近{days}日最低到最高涨幅差失败: {e}", exc_info=True)
        return None
        
    finally:
        if close_client and client:
            client.close()

