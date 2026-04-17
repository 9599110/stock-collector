"""东方财富-K线数据和技术指标获取

获取股票的K线数据（日线、周线、月线）和技术指标（MACD等）
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import pandas as pd
import numpy as np

from ....core.http_client import HttpClient
from ....utils.Logger import get_logger
from ..utils import convert_stock_code_to_market_code

logger = get_logger(__name__, level=logging.ERROR)

# API 配置
EASTMONEY_KLINE_API = "https://push2his.eastmoney.com/api/qt/stock/kline/get"


def fetch_kline_data(
    code: str,
    period: str = "day",  # day, week, month
    klt: int = 101,  # 101=日K, 102=周K, 103=月K
    count: int = 500,
    client: Optional[HttpClient] = None,
    use_proxy: Optional[bool] = None
) -> pd.DataFrame:
    """
    获取K线数据
    
    Args:
        code: 股票代码（如 688456）
        period: 周期类型（day/week/month）
        klt: K线类型（101=日K, 102=周K, 103=月K）
        count: 获取的数据条数
        client: HttpClient实例
        use_proxy: 是否使用代理
    
    Returns:
        K线数据DataFrame，包含：日期、开盘、收盘、最高、最低、成交量、成交额
    """
    if client is None:
        client = HttpClient(load_proxies_from_file=True)
    
    # 转换股票代码
    sec_id = convert_stock_code_to_market_code(code)
    
    # 构建参数
    params = {
        "secid": sec_id,
        "ut": "fa5fd1943c7b386f172d6893dbfba10b",
        "fields1": "f1,f2,f3,f4,f5,f6",
        "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61",
        "klt": klt,
        "fqt": 1,  # 复权类型：1=前复权
        "beg": "0",
        "end": "20500000",
        "lmt": count,
    }
    
    try:
        response = client.get(
            EASTMONEY_KLINE_API,
            params=params,
            use_proxy=use_proxy
        )
        response.raise_for_status()
        
        data = response.json()
        
        if data.get("rc") != 0:
            logger.error(f"获取K线数据失败: {data.get('message', '未知错误')}")
            return pd.DataFrame()
        
        klines = data.get("data", {}).get("klines", [])
        if not klines:
            logger.warning(f"未获取到K线数据: {code}")
            return pd.DataFrame()
        
        # 解析K线数据
        records = []
        for kline_str in klines:
            parts = kline_str.split(",")
            if len(parts) >= 11:
                records.append({
                    "日期": parts[0],
                    "开盘": float(parts[1]),
                    "收盘": float(parts[2]),
                    "最高": float(parts[3]),
                    "最低": float(parts[4]),
                    "成交量": float(parts[5]),
                    "成交额": float(parts[6]),
                    "振幅": float(parts[7]) if len(parts) > 7 else 0.0,
                    "涨跌幅": float(parts[8]) if len(parts) > 8 else 0.0,
                    "涨跌额": float(parts[9]) if len(parts) > 9 else 0.0,
                    "换手率": float(parts[10]) if len(parts) > 10 else 0.0,
                })
        
        df = pd.DataFrame(records)
        
        # 转换日期格式
        if not df.empty and "日期" in df.columns:
            df["日期"] = pd.to_datetime(df["日期"])
            df = df.sort_values("日期")
            df = df.reset_index(drop=True)
        
        return df
        
    except Exception as e:
        logger.error(f"获取K线数据异常: {code}, {str(e)}")
        return pd.DataFrame()


def calculate_macd(
    close_prices: pd.Series,
    fast_period: int = 12,
    slow_period: int = 26,
    signal_period: int = 9
) -> pd.DataFrame:
    """
    计算MACD指标
    
    Args:
        close_prices: 收盘价序列
        fast_period: 快线周期（默认12）
        slow_period: 慢线周期（默认26）
        signal_period: 信号线周期（默认9）
    
    Returns:
        DataFrame包含：DIF, DEA, MACD
    """
    # 计算EMA
    ema_fast = close_prices.ewm(span=fast_period, adjust=False).mean()
    ema_slow = close_prices.ewm(span=slow_period, adjust=False).mean()
    
    # DIF = EMA(12) - EMA(26)
    dif = ema_fast - ema_slow
    
    # DEA = DIF的EMA(9)
    dea = dif.ewm(span=signal_period, adjust=False).mean()
    
    # MACD = (DIF - DEA) * 2
    macd = (dif - dea) * 2
    
    result = pd.DataFrame({
        "DIF": dif,
        "DEA": dea,
        "MACD": macd
    })
    
    return result


def fetch_macd_data(
    code: str,
    period: str = "day",  # day, week, month
    client: Optional[HttpClient] = None,
    use_proxy: Optional[bool] = None
) -> Dict[str, Any]:
    """
    获取指定周期的MACD数据
    
    Args:
        code: 股票代码
        period: 周期类型（day/week/month）
        client: HttpClient实例
        use_proxy: 是否使用代理
    
    Returns:
        包含K线数据和MACD指标的字典
    """
    # 映射周期到K线类型
    period_map = {
        "day": 101,  # 日K
        "week": 102,  # 周K
        "month": 103,  # 月K
    }
    
    klt = period_map.get(period, 101)
    
    # 获取K线数据
    kline_df = fetch_kline_data(
        code=code,
        period=period,
        klt=klt,
        count=500,
        client=client,
        use_proxy=use_proxy
    )
    
    if kline_df.empty:
        return {
            "success": False,
            "error": "未获取到K线数据",
            "period": period,
            "kline_data": pd.DataFrame(),
            "macd_data": pd.DataFrame(),
        }
    
    # 计算MACD
    if "收盘" in kline_df.columns:
        macd_df = calculate_macd(kline_df["收盘"])
        
        # 合并数据
        result_df = pd.concat([kline_df, macd_df], axis=1)
        
        return {
            "success": True,
            "period": period,
            "kline_data": kline_df,
            "macd_data": macd_df,
            "combined_data": result_df,
        }
    else:
        return {
            "success": False,
            "error": "K线数据缺少收盘价",
            "period": period,
            "kline_data": kline_df,
            "macd_data": pd.DataFrame(),
        }


def fetch_all_macd(
    code: str,
    client: Optional[HttpClient] = None,
    use_proxy: Optional[bool] = None
) -> Dict[str, Any]:
    """
    获取日、周、月MACD数据
    
    Args:
        code: 股票代码
        client: HttpClient实例
        use_proxy: 是否使用代理
    
    Returns:
        包含日、周、月MACD数据的字典
    """
    result = {
        "code": code,
        "day": None,
        "week": None,
        "month": None,
    }
    
    for period in ["day", "week", "month"]:
        try:
            period_data = fetch_macd_data(
                code=code,
                period=period,
                client=client,
                use_proxy=use_proxy
            )
            result[period] = period_data
        except Exception as e:
            logger.error(f"获取{period}MACD数据失败: {code}, {str(e)}")
            result[period] = {
                "success": False,
                "error": str(e),
                "period": period,
            }
    
    return result

