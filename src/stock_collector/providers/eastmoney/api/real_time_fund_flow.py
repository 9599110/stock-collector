"""东方财富-实时资金流数据获取

获取股票的实时资金流向数据（主力、超大单、大单、中单、小单）

移植自:
    /Users/cy/myProject/python/stock-spider/collect/eastmoney/crawling/real_time_fund_flow.py
"""

from __future__ import annotations

import logging
import random
from datetime import datetime
from typing import Any, Dict, Optional

import pandas as pd

# 使用相对导入（包内模块标准做法）
from ....core.http_client import HttpClient
from ....utils.Logger import get_logger
from ..utils import convert_stock_code_to_market_code, create_http_client_if_needed, get_use_proxy_from_config, format_number_with_separator

logger = get_logger(__name__, level=logging.ERROR)

# API 配置
EASTMONEY_API_BASE = "push2.eastmoney.com"
EASTMONEY_API_PATH = "/api/qt/ulist.np/get"
EASTMONEY_SUBDOMAIN_MIN = 30
EASTMONEY_SUBDOMAIN_MAX = 99
DEFAULT_UT = "b2884a393a59ad64002292a3e90d46a5"

# API 字段列表
FIELDS = (
    "f62,f184,f66,f69,f72,f75,f78,f81,f84,f87,f64,f65,f70,f71,f76,f77,f82,f83,"
    "f164,f166,f168,f170,f172,f252,f253,f254,f255,f256,f124,f6,f278,f279,f280,"
    "f281,f282"
)

# 列名映射（按 API 返回的字段顺序）
COLUMN_NAMES = [
    "总成交", "主力流入", "超大单流入", "超大单流出", "超大单净流入", "超大单净比",
    "大单流入", "大单流出", "大单净流入", "大单净比", "中单流入", "中单流出",
    "中单净流入", "中单净比", "小单流入", "小单流出", "小单净流入", "小单净比",
    "f124", "f164", "f166", "f168", "f170", "f172", "主力净比", "f252", "f253",
    "f254", "f255", "f256", "f278", "f279", "f280", "f281", "f282"
]

# 需要转换为数值的列
NUMERIC_COLUMNS = [
    "总成交", "主力流入", "超大单流入", "超大单流出", "超大单净流入", "超大单净比",
    "大单流入", "大单流出", "大单净流入", "大单净比", "中单流入", "中单流出",
    "中单净流入", "中单净比", "小单流入", "小单流出", "小单净流入", "小单净比",
    "主力净比"
]


def fetch_real_time_fund_flow(
    code: str,
    client: Optional[HttpClient] = None,
    use_proxy: Optional[bool] = None,
) -> pd.DataFrame:
    """获取股票的实时资金流数据
    
    Args:
        code: 股票代码，例如 "600410" 或 "300420"
        client: HttpClient实例，如果为None则创建一个默认实例
        use_proxy: 是否使用代理，如果为None则从配置读取
        
    Returns:
        pd.DataFrame: 包含实时资金流数据的DataFrame，如果获取失败返回空DataFrame
        
    数据字段包括：
    - 总成交
    - 主力流入、主力净比
    - 超大单流入、超大单流出、超大单净流入、超大单净比
    - 大单流入、大单流出、大单净流入、大单净比
    - 中单流入、中单流出、中单净流入、中单净比
    - 小单流入、小单流出、小单净流入、小单净比
    """
    # 从配置读取默认值
    # 使用共享工具函数创建客户端
    use_proxy = get_use_proxy_from_config(use_proxy)
    client, close_client = create_http_client_if_needed(client, use_proxy)
    
    try:
        # 转换为市场代码格式
        market_code = convert_stock_code_to_market_code(code)
        
        # 构建URL
        subdomain = random.randint(EASTMONEY_SUBDOMAIN_MIN, EASTMONEY_SUBDOMAIN_MAX)
        url = f"https://{subdomain}.{EASTMONEY_API_BASE}{EASTMONEY_API_PATH}"
        fallback_url = f"https://{EASTMONEY_API_BASE}{EASTMONEY_API_PATH}"
        
        params = {
            "fltt": "2",
            "secids": market_code,
            "fields": FIELDS,
            "ut": DEFAULT_UT,
            "_": round(datetime.now().timestamp() * 1000)
        }
        
        logger.debug(f"请求实时资金流数据: {url}, 股票代码: {code} ({market_code})")
        
        try:
            response = client.get(url, params=params, use_proxy=use_proxy)
            response.raise_for_status()
            
            data_json = response.json()
        except Exception as e:
            err_msg = str(e)
            if "Failed to resolve" in err_msg or "NameResolutionError" in err_msg or "nodename nor servname provided" in err_msg:
                try:
                    logger.warning(
                        f"实时资金流域名解析失败，切换到 {fallback_url} 重试: code={code}, error={err_msg}"
                    )
                    response = client.get(fallback_url, params=params, use_proxy=use_proxy)
                    response.raise_for_status()
                    data_json = response.json()
                except Exception as e2:
                    logger.error(f"获取实时资金流数据失败: {code}, 错误: {e2}")
                    return pd.DataFrame()
            else:
                logger.error(f"获取实时资金流数据失败: {code}, 错误: {e}")
                return pd.DataFrame()
        
        # 检查数据是否有效
        if not (data_json.get("data") and data_json["data"].get("diff")):
            logger.warning(f"股票 {code} 的实时资金流数据为空")
            return pd.DataFrame()
        
        # 构建DataFrame
        temp_df = pd.DataFrame(data_json["data"]["diff"])
        
        # 检查列数是否匹配
        if len(temp_df.columns) != len(COLUMN_NAMES):
            logger.warning(
                f"列数不匹配: 期望 {len(COLUMN_NAMES)}, 实际 {len(temp_df.columns)}"
            )
            # 只使用实际存在的列
            min_cols = min(len(temp_df.columns), len(COLUMN_NAMES))
            temp_df.columns = COLUMN_NAMES[:min_cols]
        else:
            temp_df.columns = COLUMN_NAMES
        
        # 过滤掉 f 开头的未使用列
        temp_df = temp_df[[col for col in temp_df.columns if not col.startswith("f")]]
        
        # 批量转换数值类型
        numeric_cols = [col for col in NUMERIC_COLUMNS if col in temp_df.columns]
        if numeric_cols:
            temp_df[numeric_cols] = temp_df[numeric_cols].apply(
                pd.to_numeric, errors="coerce"
            )
        
        logger.debug(f"成功获取股票 {code} 的实时资金流数据")
        return temp_df
        
    finally:
        if close_client and client:
            client.close()


def format_real_time_fund_flow(df: pd.DataFrame) -> str:
    """格式化实时资金流数据为可读字符串
    
    Args:
        df: 实时资金流数据的DataFrame
        
    Returns:
        格式化后的字符串
    """
    if df.empty:
        return "无数据"
    
    result_lines = []
    for index, row in df.iterrows():
        # 辅助函数：安全获取数值，处理NaN
        def safe_get(key: str, default: float = 0.0) -> float:
            val = row.get(key, default)
            if pd.isna(val):
                return default
            return float(val)
        
        # 总成交和主力
        total_line = (
            f"total: {format_number_with_separator(safe_get('总成交'))}\t"
            f"in: {format_number_with_separator(safe_get('主力流入'))}, "
            f"ratio: {safe_get('主力净比'):.2f}"
        )
        result_lines.append(total_line)
        
        # 超大单和大单
        large_line = (
            f"in: {format_number_with_separator(safe_get('超大单流入'))}, "
            f"out: {format_number_with_separator(safe_get('超大单流出'))}, "
            f"diff: {format_number_with_separator(safe_get('超大单净流入'))}, "
            f"ratio: {safe_get('超大单净比'):.2f}\t"
            f"in: {format_number_with_separator(safe_get('大单流入'))}, "
            f"out: {format_number_with_separator(safe_get('大单流出'))}, "
            f"diff: {format_number_with_separator(safe_get('大单净流入'))}, "
            f"ratio: {safe_get('大单净比'):.2f}"
        )
        result_lines.append(large_line)
        
        # 中单和小单
        small_line = (
            f"in: {format_number_with_separator(safe_get('中单流入'))}, "
            f"out: {format_number_with_separator(safe_get('中单流出'))}, "
            f"diff: {format_number_with_separator(safe_get('中单净流入'))}, "
            f"ratio: {safe_get('中单净比'):.2f}\t"
            f"in: {format_number_with_separator(safe_get('小单流入'))}, "
            f"out: {format_number_with_separator(safe_get('小单流出'))}, "
            f"diff: {format_number_with_separator(safe_get('小单净流入'))}, "
            f"ratio: {safe_get('小单净比'):.2f}"
        )
        result_lines.append(small_line)
    
    return "\n".join(result_lines)


__all__ = [
    "fetch_real_time_fund_flow",
    "format_real_time_fund_flow",
]
