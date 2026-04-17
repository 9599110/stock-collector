"""东方财富-实时价格数据获取

获取股票的实时价格、买卖盘、委比等数据

移植自:
    /Users/cy/myProject/python/stock-spider/collect/eastmoney/crawling/real_time_prices.py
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
from ..utils import convert_stock_code_to_market_code, create_http_client_if_needed, get_use_proxy_from_config

logger = get_logger(__name__, level=logging.ERROR)

# API 配置
EASTMONEY_API_BASE = "push2.eastmoney.com"
EASTMONEY_API_PATH = "/api/qt/stock/get"
EASTMONEY_SUBDOMAIN_MIN = 30
EASTMONEY_SUBDOMAIN_MAX = 99
DEFAULT_UT = "fa5fd1943c7b386f172d6893dbfba10b"

# API 字段列表（按顺序）
FIELDS = (
    "f58,f734,f107,f57,f43,f59,f169,f301,f60,f170,f152,f177,f111,f46,f44,f45,"
    "f47,f260,f48,f261,f279,f277,f278,f288,f19,f17,f531,f15,f13,f11,f20,f18,"
    "f16,f14,f12,f39,f37,f35,f33,f31,f40,f38,f36,f34,f32,f211,f212,f213,f214,"
    "f215,f210,f209,f208,f207,f206,f161,f49,f171,f50,f86,f84,f85,f168,f108,"
    "f116,f167,f164,f162,f163,f92,f71,f117,f292,f51,f52,f191,f192,f262,f294,"
    "f295,f269,f270,f256,f257,f285,f286,f748,f747"
)

# 列名映射（按 API 返回的字段顺序）
COLUMN_NAMES = [
    "最新价", "最高", "最低", "今开", "总手", "金额", "外盘", "量比", "涨停", "跌停",
    "代码", "名称", "-", "昨收", "均价", "-", "-", "-", "-", "-", "-", "-", "市值",
    "流通", "-", "内盘", "市赢", "-", "-", "市净", "换手", "涨跌", "涨幅", "-", "-",
    "委比", "委差", "-", "-", "-", "-", "-", "-", "-", "-", "-", "-", "-", "-",
    "-", "-", "-", "-", "-", "卖五价", "卖五量", "卖四价", "卖四量", "卖三价",
    "卖三量", "卖二价", "卖二量", "卖一价", "卖一量", "买一价", "买一量", "买二价",
    "买二量", "买三价", "买三量", "买四价", "买四量", "买五价", "买五量", "-", "-", "-"
]

# 需要转换为数值的列
NUMERIC_COLUMNS = [
    "最新价", "最高", "最低", "今开", "总手", "金额", "外盘", "量比", "涨停", "跌停",
    "昨收", "均价", "市值", "流通", "内盘", "市赢", "市净", "换手", "涨跌", "涨幅",
    "委比", "委差", "卖五价", "卖五量", "卖四价", "卖四量", "卖三价", "卖三量",
    "卖二价", "卖二量", "卖一价", "卖一量", "买一价", "买一量", "买二价", "买二量",
    "买三价", "买三量", "买四价", "买四量", "买五价", "买五量"
]


def fetch_real_time_prices(
    code: str,
    client: Optional[HttpClient] = None,
    use_proxy: Optional[bool] = None,
) -> pd.DataFrame:
    """获取股票的实时价格数据
    
    Args:
        code: 股票代码，例如 "600410" 或 "300420"
        client: HttpClient实例，如果为None则创建一个默认实例
        use_proxy: 是否使用代理，如果为None则从配置读取
        
    Returns:
        pd.DataFrame: 包含实时价格数据的DataFrame，如果获取失败返回空DataFrame
        
    数据字段包括：
    - 最新价、最高、最低、今开、昨收
    - 总手、金额、外盘、内盘、量比
    - 涨停、跌停、市值、流通
    - 市赢、市净、换手、涨跌、涨幅
    - 委比、委差
    - 买一价~买五价、买一量~买五量
    - 卖一价~卖五价、卖一量~卖五量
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
            "invt": "2",
            "fltt": "1",
            "fields": FIELDS,
            "secid": market_code,
            "ut": DEFAULT_UT,
            "wbp2u": "|0|0|0|web",
            "dect": "1",
            "_": round(datetime.now().timestamp() * 1000)
        }
        
        logger.debug(f"请求实时价格数据: {url}, 股票代码: {code} ({market_code})")
        
        # HttpClient 已经内置了重试机制：
        # 1. urllib3 Retry 策略（默认 max_retries=3，针对状态码 429, 500, 502, 503, 504）
        # 2. 代理错误重试（检测到代理相关错误时，移除失败代理并重试一次）
        # 因此这里不需要额外重试，直接调用即可
        try:
            response = client.get(url, params=params, use_proxy=use_proxy)
            response.raise_for_status()
            
            data_json = response.json()
        except Exception as e:
            # 兜底：部分环境/代理会偶发解析失败（如 56.push2.eastmoney.com 无法解析）
            # 这种情况换成无子域名的 push2.eastmoney.com 再试一次，通常可恢复
            err_msg = str(e)
            if "Failed to resolve" in err_msg or "NameResolutionError" in err_msg or "nodename nor servname provided" in err_msg:
                try:
                    logger.warning(
                        f"实时价格域名解析失败，切换到 {fallback_url} 重试: code={code}, error={err_msg}"
                    )
                    response = client.get(fallback_url, params=params, use_proxy=use_proxy)
                    response.raise_for_status()
                    data_json = response.json()
                except Exception as e2:
                    logger.error(f"获取实时价格数据失败: {code}, 错误: {e2}")
                    return pd.DataFrame()
            else:
                # HttpClient 已经处理了重试，如果仍然失败，记录错误并返回空DataFrame
                logger.error(f"获取实时价格数据失败: {code}, 错误: {e}")
                return pd.DataFrame()
        
        # 检查数据是否有效
        if not (data_json.get("data") and data_json["data"]):
            logger.warning(f"股票 {code} 的实时价格数据为空")
            return pd.DataFrame()
        
        # 构建DataFrame
        temp_df = pd.DataFrame([data_json["data"]])
        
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
        
        # 过滤掉 "-" 列
        temp_df = temp_df[[col for col in temp_df.columns if col != "-"]]
        
        # 批量转换数值类型
        numeric_cols = [col for col in NUMERIC_COLUMNS if col in temp_df.columns]
        if numeric_cols:
            temp_df[numeric_cols] = temp_df[numeric_cols].apply(
                pd.to_numeric, errors="coerce"
            )
        
        logger.debug(f"成功获取股票 {code} 的实时价格数据")
        return temp_df
        
    finally:
        if close_client and client:
            client.close()


def format_real_time_prices(df: pd.DataFrame) -> str:
    """格式化实时价格数据为可读字符串
    
    Args:
        df: 实时价格数据的DataFrame
        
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
        
        # 辅助函数：安全获取字符串值
        def safe_get_str(key: str, default: str = "N/A") -> str:
            val = row.get(key, default)
            if pd.isna(val):
                return default
            return str(val)
        
        # 计算买卖盘总量和金额
        buy_volume = (
            safe_get("买一量") + safe_get("买二量") + safe_get("买三量") +
            safe_get("买四量") + safe_get("买五量")
        )
        sell_volume = (
            safe_get("卖一量") + safe_get("卖二量") + safe_get("卖三量") +
            safe_get("卖四量") + safe_get("卖五量")
        )
        buy_money = (
            safe_get("买一价") * safe_get("买一量") +
            safe_get("买二价") * safe_get("买二量") +
            safe_get("买三价") * safe_get("买三量") +
            safe_get("买四价") * safe_get("买四量") +
            safe_get("买五价") * safe_get("买五量")
        )
        sell_money = (
            safe_get("卖一价") * safe_get("卖一量") +
            safe_get("卖二价") * safe_get("卖二量") +
            safe_get("卖三价") * safe_get("卖三量") +
            safe_get("卖四价") * safe_get("卖四量") +
            safe_get("卖五价") * safe_get("卖五量")
        )
        
        # 委比转换为小数
        commission_ratio_val = safe_get("委比")
        commission_ratio = commission_ratio_val / 100.0 if commission_ratio_val != 0 else 0.0
        
        # 基本信息
        info_line = (
            f"{safe_get_str('代码')}: {safe_get('最新价', 0.0):.2f}\t"
            f"{safe_get('内盘', 0.0):.0f}\t{safe_get('外盘', 0.0):.0f}\t"
            f"{commission_ratio:.2f}\t{buy_volume:.0f}\t{sell_volume:.0f}\t"
            f"{buy_money:.2f}\t{sell_money:.2f}"
        )
        result_lines.append(info_line)
        
        # 卖盘
        sell_line = (
            f"{safe_get('卖五价', 0.0):.2f}: {safe_get('卖五量', 0.0):.0f}\t"
            f"{safe_get('卖四价', 0.0):.2f}: {safe_get('卖四量', 0.0):.0f}\t"
            f"{safe_get('卖三价', 0.0):.2f}: {safe_get('卖三量', 0.0):.0f}\t"
            f"{safe_get('卖二价', 0.0):.2f}: {safe_get('卖二量', 0.0):.0f}\t"
            f"{safe_get('卖一价', 0.0):.2f}: {safe_get('卖一量', 0.0):.0f}"
        )
        result_lines.append(sell_line)
        
        # 买盘
        buy_line = (
            f"{safe_get('买一价', 0.0):.2f}: {safe_get('买一量', 0.0):.0f}\t"
            f"{safe_get('买二价', 0.0):.2f}: {safe_get('买二量', 0.0):.0f}\t"
            f"{safe_get('买三价', 0.0):.2f}: {safe_get('买三量', 0.0):.0f}\t"
            f"{safe_get('买四价', 0.0):.2f}: {safe_get('买四量', 0.0):.0f}\t"
            f"{safe_get('买五价', 0.0):.2f}: {safe_get('买五量', 0.0):.0f}"
        )
        result_lines.append(buy_line)
    
    return "\n".join(result_lines)


__all__ = [
    "fetch_real_time_prices",
    "format_real_time_prices",
]

