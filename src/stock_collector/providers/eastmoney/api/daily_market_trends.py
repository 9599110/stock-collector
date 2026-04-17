"""东方财富-股票历史K线数据接口封装.

迁移自旧项目:
    /Users/cy/myProject/python/stock-spider/collect/eastmoney/crawling/daily_market_trends.py

在保持原有业务逻辑的基础上，做了以下改进:
- 使用项目统一的 HttpClient 封装（随机 UA、代理、重试等）
- 使用项目统一的 Logger
- 支持配置管理
- 改进类型提示和错误处理
- 根据实际API响应结构优化数据解析
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

import pandas as pd

# 使用相对导入（包内模块标准做法）
from ....config import load_config
from ....core.http_client import HttpClient
from ....utils.Logger import get_logger
from ..utils import convert_stock_code_to_market_code

logger = get_logger(__name__)

# 东方财富K线数据接口配置常量
_EM_KLINE_API_URL = "https://push2his.eastmoney.com/api/qt/stock/kline/get"
_EM_DEFAULT_UT = "fa5fd1943c7b386f172d6893dbfba10b"

# 复权类型映射
_ADJUST_DICT = {"qfq": "1", "hfq": "2", "": "0"}

# 周期类型映射
_PERIOD_DICT = {"daily": "101", "weekly": "102", "monthly": "103"}


def daily_market_trends(
    symbol: str = "000001",
    period: str = "daily",
    start_date: str = "19700101",
    end_date: str = "20500101",
    adjust: str = "",
    client: Optional[HttpClient] = None,
    use_proxy: Optional[bool] = None,
) -> pd.DataFrame:
    """
    东方财富网-行情首页-沪深京 A 股-每日行情
    
    https://quote.eastmoney.com/concept/sh603777.html?from=classic
    
    Args:
        symbol: 股票代码，例如 "600519" 或 "0.300521"（如果包含点号则视为市场代码格式）
        period: 周期类型，可选值: {'daily', 'weekly', 'monthly'}，默认 'daily'
        start_date: 开始日期，格式: "YYYYMMDD"，默认 "19700101"
        end_date: 结束日期，格式: "YYYYMMDD"，默认 "20500101"
        adjust: 复权类型，可选值: {"qfq": "前复权", "hfq": "后复权", "": "不复权"}，默认 ""
        client: HttpClient 实例，如果为 None 则创建新实例
        use_proxy: 是否使用代理，如果为 None 则根据 HttpClient 配置决定
        
    Returns:
        每日行情 DataFrame，包含以下列:
        - 日期: 交易日期
        - 开盘: 开盘价
        - 收盘: 收盘价
        - 最高: 最高价
        - 最低: 最低价
        - 成交量: 成交量（手）
        - 成交额: 成交额（元）
        - 振幅: 振幅（%）
        - 涨跌幅: 涨跌幅（%）
        - 涨跌额: 涨跌额（元）
        - 换手率: 换手率（%）
        
        如果请求失败或数据为空，返回空的 DataFrame
    """
    # 参数验证
    if period not in _PERIOD_DICT:
        raise ValueError(f"period 必须是 {{'daily', 'weekly', 'monthly'}} 之一，当前值: {period}")
    
    if adjust not in _ADJUST_DICT:
        raise ValueError(f"adjust 必须是 {{'qfq', 'hfq', ''}} 之一，当前值: {adjust}")
    
    # 转换股票代码为市场代码格式（如果需要）
    secid = convert_stock_code_to_market_code(symbol)
    
    # 构建请求参数
    params = {
        "fields1": "f1,f2,f3,f4,f5,f6",
        "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f116",
        "ut": _EM_DEFAULT_UT,
        "klt": _PERIOD_DICT[period],
        "fqt": _ADJUST_DICT[adjust],
        "secid": secid,
        "beg": start_date,
        "end": end_date,
        "_": round(datetime.now().timestamp() * 1000),
    }
    
    # 创建或使用传入的 HttpClient
    if client is None:
        config = load_config()
        client = HttpClient(
            timeout=config.request.timeout,
            max_retries=config.request.retries,
        )
        should_close = True
    else:
        should_close = False
    
    try:
        # 发送请求
        logger.debug(f"请求K线数据: symbol={symbol}, period={period}, start_date={start_date}, end_date={end_date}")
        
        if use_proxy is None:
            # 如果未指定，根据 HttpClient 是否有代理来决定
            use_proxy = bool(client.proxies_list)
        
        response = client.get(
            _EM_KLINE_API_URL,
            params=params,
            use_proxy=use_proxy,
        )
        
        # 解析响应
        data_json = response.json()
        
        if not (data_json.get("data") and data_json["data"].get("klines")):
            logger.warning(f"未获取到K线数据: symbol={symbol}, response={data_json}")
            return pd.DataFrame()
        
        # 解析K线数据
        klines = data_json["data"]["klines"]
        if not klines:
            logger.warning(f"K线数据为空: symbol={symbol}")
            return pd.DataFrame()
        
        # 将字符串数据转换为DataFrame
        temp_df = pd.DataFrame(
            [item.split(",") for item in klines]
        )
        
        # 设置列名
        temp_df.columns = [
            "日期",
            "开盘",
            "收盘",
            "最高",
            "最低",
            "成交量",
            "成交额",
            "振幅",
            "涨跌幅",
            "涨跌额",
            "换手率",
        ]
        
        # 设置日期索引
        temp_df.index = pd.to_datetime(temp_df["日期"])
        temp_df.reset_index(inplace=True, drop=True)
        
        # 转换数据类型
        numeric_columns = [
            "开盘", "收盘", "最高", "最低", "成交量", "成交额",
            "振幅", "涨跌幅", "涨跌额", "换手率"
        ]
        for col in numeric_columns:
            temp_df[col] = pd.to_numeric(temp_df[col], errors='coerce')
        
        logger.info(f"成功获取K线数据: symbol={symbol}, 记录数={len(temp_df)}")
        return temp_df
        
    except Exception as e:
        logger.error(f"获取K线数据失败: symbol={symbol}, error={str(e)}", exc_info=True)
        return pd.DataFrame()
        
    finally:
        # 如果创建了新的 HttpClient，则关闭它
        if should_close:
            client.close()


if __name__ == "__main__":
    # 测试代码
    from stock_collector.core.http_client import HttpClient
    
    # 创建 HttpClient
    client = HttpClient()
    
    try:
        # 测试获取K线数据
        date_start = "20241101"
        date_end = "20241129"
        
        data = daily_market_trends(
            symbol="300521",
            period="daily",
            start_date=date_start,
            end_date=date_end,
            adjust="",
            client=client,
        )
        
        print(f"获取到 {len(data)} 条记录")
        if not data.empty:
            print("\n前5条记录:")
            print(data.head())
            print("\n数据统计:")
            print(data.describe())
    finally:
        client.close()

