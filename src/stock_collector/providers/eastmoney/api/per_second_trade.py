"""东方财富-沪深京 A 股每秒成交数据接口封装.

迁移自旧项目:
    /Users/cy/myProject/python/stock-spider/collect/eastmoney/today_per_second_trade.py

在保持原有业务逻辑的基础上，做了以下改进:
- 使用项目统一的 HttpClient 封装（随机 UA、代理、重试等）
- 使用项目统一的 Logger
- 支持配置管理
- 改进类型提示和错误处理
- 根据实际API响应结构优化数据解析
"""

from __future__ import annotations

import logging
import random
from datetime import date, datetime
from typing import Any, Optional

import pandas as pd

# 使用相对导入（包内模块标准做法）
from ....core.http_client import HttpClient
from ....utils.Logger import get_logger
from ..utils import get_use_proxy_from_config

logger = get_logger(__name__, level=logging.INFO)

# 东方财富每秒成交接口配置常量
_EM_PER_SECOND_TRADE_HOST_TEMPLATE = "https://{sub}.push2.eastmoney.com"
_EM_PER_SECOND_TRADE_PATH = "/api/qt/stock/details/get"
_EM_DEFAULT_UT = "bd1d9ddb04089700cf9c27f6f7426281"
_EM_PER_SECOND_TRADE_FALLBACK_BASE = "https://push2.eastmoney.com"


def _build_params(sec_id: str) -> dict:
    """构建东方财富-每秒成交接口参数.
    
    Args:
        sec_id: 股票代码，格式为 "市场代码.股票代码"，例如 "0.300521"（深交所）或 "1.600519"（上交所）
    
    Returns:
        参数字典
    """
    return {
        "fields1": "f1,f2,f3,f4",
        "fields2": "f51,f52,f53,f54,f55",
        "mpi": "2000",
        "ut": _EM_DEFAULT_UT,
        "fltt": "2",
        "pos": "-0",
        "secid": sec_id,
        "wbp2u": "|0|0|0|web",
    }


def fetch_per_second_trade(
    client: HttpClient,
    sec_id: str,
    trade_date: Optional[date] = None,
    use_proxy: Optional[bool] = None,
) -> dict[str, Any]:
    """获取东方财富-沪深京 A 股-每秒成交数据.
    
    接口说明:
        https://{sub}.push2.eastmoney.com/api/qt/stock/details/get
        
    API 响应格式:
        {
            "rc": 0,           // 返回码（0表示成功）
            "rt": 12,          // 响应时间（毫秒）
            "svr": 177617619,  // 服务器ID
            "lt": 1,           // 未知字段
            "full": 1,         // 是否完整数据
            "dlmkts": "",      // 未知字段
            "data": {
                "code": "600977",           // 股票代码
                "market": 1,                // 市场代码（1=沪市, 0=深市）
                "decimal": 2,                // 价格小数位数
                "prePrice": 16.73,          // 前收盘价
                "details": [                // 交易明细数组
                    "09:15:03,17.01,146,0,4",
                    "09:15:06,16.91,419,0,4",
                    ...
                ]
            }
        }
        
    数据格式说明:
        - details 中的每个字符串格式: "时间,价格,成交量,字段3,字段4"
        - 时间格式: "HH:MM:SS"，精确到秒
        - 价格: 浮点数，保留2位小数
        - 成交量: 整数，表示该时间点的成交量（手）
        - 字段3: 整数，范围0-919，可能表示累计成交量或状态标识
        - 字段4: 整数，取值1、2、4，表示交易类型
            - 1: 卖出
            - 2: 买入
            - 4: 集合竞价（注意：9:20:00之前的数据无意义，应过滤）
    
    Args:
        client: HttpClient 实例
        sec_id: 股票代码，格式为 "市场代码.股票代码"
            - 深交所: "0.股票代码" (例如: "0.300521")
            - 上交所: "1.股票代码" (例如: "1.600519")
            - 北交所: "0.股票代码" (例如: "0.830001")
        trade_date: 交易日期，如果为None则使用当前日期
        use_proxy: 是否使用代理，如果为None则从配置读取
    
    Returns:
        dict: 包含以下键的字典:
            - "success": bool - 是否成功
            - "code": str - 股票代码
            - "market": int - 市场代码
            - "decimal": int - 价格小数位数
            - "pre_price": float - 前收盘价
            - "data": pd.DataFrame - 交易明细数据，包含以下列:
                - "datetime": datetime - 成交时间（包含日期和时间）
                - "price": float - 成交价格
                - "volume": int - 成交数量（手）
                - "field3": int - 字段3（可能为累计成交量或状态）
                - "trade_type": int - 交易类型（1=买入, 2=卖出, 4=其他）
            - "total_records": int - 总记录数
            - "rc": int - API返回码
            - "rt": int - API响应时间（毫秒）
            - "error": Optional[str] - 错误信息（如果有）
        
        如果请求失败，返回包含 success=False 和 error 信息的字典
    """
    # 确定交易日期
    if trade_date is None:
        trade_date = date.today()
    elif isinstance(trade_date, str):
        trade_date = date.fromisoformat(trade_date)
    
    trade_date_str = trade_date.isoformat()
    
    # 从配置读取默认值
    use_proxy = get_use_proxy_from_config(use_proxy)
    
    # 东方财富接口使用 push2 子域名，通常为 30~99 的随机数
    rand_sub = random.randint(30, 99)
    base_url = _EM_PER_SECOND_TRADE_HOST_TEMPLATE.format(sub=rand_sub)
    url = f"{base_url}{_EM_PER_SECOND_TRADE_PATH}"
    fallback_url = f"{_EM_PER_SECOND_TRADE_FALLBACK_BASE}{_EM_PER_SECOND_TRADE_PATH}"
    params = _build_params(sec_id)
    
    try:
        try:
            response = client.get(url, params=params, use_proxy=use_proxy)
            response_json = response.json()
        except Exception as e:
            err_msg = str(e)
            if "Failed to resolve" in err_msg or "NameResolutionError" in err_msg or "nodename nor servname provided" in err_msg:
                logger.warning(
                    f"每秒成交域名解析失败，切换到 {fallback_url} 重试: sec_id={sec_id}, error={err_msg}"
                )
                response = client.get(fallback_url, params=params, use_proxy=use_proxy)
                response_json = response.json()
            else:
                raise
        
        # 检查返回码
        rc = response_json.get("rc", -1)
        rt = response_json.get("rt", 0)
        
        if rc != 0:
            error_msg = f"API返回非成功状态码: rc={rc}"
            logger.warning(f"获取每秒成交数据失败: sec_id={sec_id}, date={trade_date_str}, {error_msg}")
            return {
                "success": False,
                "code": "",
                "market": 0,
                "decimal": 2,
                "pre_price": 0.0,
                "data": pd.DataFrame(),
                "total_records": 0,
                "rc": rc,
                "rt": rt,
                "error": error_msg,
            }
        
        # 提取数据主体
        data_section = response_json.get("data", {})
        if not data_section:
            error_msg = "API响应中缺少data字段"
            logger.warning(f"获取每秒成交数据失败: sec_id={sec_id}, date={trade_date_str}, {error_msg}")
            return {
                "success": False,
                "code": "",
                "market": 0,
                "decimal": 2,
                "pre_price": 0.0,
                "data": pd.DataFrame(),
                "total_records": 0,
                "rc": rc,
                "rt": rt,
                "error": error_msg,
            }
        
        # 提取股票基本信息
        stock_code = data_section.get("code", "")
        market = data_section.get("market", 0)
        decimal_places = data_section.get("decimal", 2)
        pre_price = data_section.get("prePrice", 0.0)
        
        # 提取交易明细
        details = data_section.get("details", [])
        if not details:
            logger.warning(f"获取每秒成交数据为空: sec_id={sec_id}, date={trade_date_str}")
            return {
                "success": True,
                "code": stock_code,
                "market": market,
                "decimal": decimal_places,
                "pre_price": pre_price,
                "data": pd.DataFrame(),
                "total_records": 0,
                "rc": rc,
                "rt": rt,
                "error": None,
            }
        
        # 解析数据：details 是字符串列表，每个字符串格式为 "时间,价格,成交量,字段3,字段4"
        # 注意：字段4中，1=卖出，2=买入，4=集合竞价
        # 集合竞价：9:20:00之前的数据无意义，9:20:00之后的数据有效，最后一笔才是开盘价
        try:
            parsed_data = []
            auction_data = []  # 用于存储集合竞价数据
            
            for item in details:
                parts = item.split(",")
                if len(parts) >= 5:
                    time_str = parts[0].strip()
                    trade_type = int(parts[4].strip())
                    
                    # 处理集合竞价数据（类型4）
                    if trade_type == 4:
                        try:
                            hour = int(time_str.split(":")[0])
                            minute = int(time_str.split(":")[1])
                            second = int(time_str.split(":")[2])
                            
                            # 只保留9:20:00之后的集合竞价数据
                            if hour == 9 and (minute < 20 or (minute == 20 and second == 0)):
                                continue  # 跳过9:20:00之前的集合竞价数据
                            
                            # 保存集合竞价数据，用于后续处理
                            auction_data.append({
                                "time": time_str,
                                "price": float(parts[1].strip()),
                                "volume": int(parts[2].strip()),
                                "field3": int(parts[3].strip()),
                                "trade_type": trade_type,
                            })
                        except (ValueError, IndexError):
                            pass  # 如果时间解析失败，跳过该记录
                    else:
                        # 非集合竞价数据直接添加
                        parsed_data.append({
                            "time": time_str,
                            "price": parts[1].strip(),
                            "volume": parts[2].strip(),
                            "field3": parts[3].strip(),
                            "trade_type": trade_type,
                        })
            
            # 处理集合竞价数据：只保留最后一笔作为开盘价（真实交易）
            # 注意：最后一笔之前的集合竞价数据代表多空双方博弈，不参与实际交易
            if auction_data:
                # 按时间排序
                auction_data_sorted = sorted(auction_data, key=lambda x: x["time"])
                last_auction = auction_data_sorted[-1]  # 最后一笔是真实交易（开盘价）
                # 前面的数据是博弈数据，不添加到实际交易数据中
                
                # 将集合竞价的最后一笔（真实交易）添加到数据中，标记为开盘价
                parsed_data.insert(0, {
                    "time": last_auction["time"],
                    "price": str(last_auction["price"]),
                    "volume": str(last_auction["volume"]),
                    "field3": str(last_auction["field3"]),
                    "trade_type": last_auction["trade_type"],
                })
            
            if not parsed_data:
                logger.warning(f"解析交易明细数据为空: sec_id={sec_id}, date={trade_date_str}")
                return {
                    "success": True,
                    "code": stock_code,
                    "market": market,
                    "decimal": decimal_places,
                    "pre_price": pre_price,
                    "data": pd.DataFrame(),
                    "total_records": 0,
                    "rc": rc,
                    "rt": rt,
                    "error": None,
                }
            
            # 创建DataFrame
            temp_df = pd.DataFrame(parsed_data)
        
        # 数据类型转换
        # 1. 日期时间：将时间字符串与交易日期组合
            temp_df["datetime"] = pd.to_datetime(
                trade_date_str + " " + temp_df["time"],
            format="%Y-%m-%d %H:%M:%S",
            errors="coerce"
        )
        
        # 2. 数值字段转换
            temp_df["price"] = pd.to_numeric(temp_df["price"], errors="coerce")
            temp_df["volume"] = pd.to_numeric(temp_df["volume"], errors="coerce").astype("Int64")
            temp_df["field3"] = pd.to_numeric(temp_df["field3"], errors="coerce").astype("Int64")
            temp_df["trade_type"] = pd.to_numeric(temp_df["trade_type"], errors="coerce").astype("Int64")
        
            # 重新排列列顺序：datetime, price, volume, field3, trade_type
            temp_df = temp_df[["datetime", "price", "volume", "field3", "trade_type"]]
        
        # 删除无效的日期时间行
            temp_df = temp_df.dropna(subset=["datetime"])
        
            logger.debug(
                f"获取每秒成交数据成功: sec_id={sec_id}, code={stock_code}, "
                f"date={trade_date_str}, 记录数={len(temp_df)}, "
                f"响应时间={rt}ms"
        )
        
            return {
                "success": True,
                "code": stock_code,
                "market": market,
                "decimal": decimal_places,
                "pre_price": pre_price,
                "data": temp_df,
                "total_records": len(temp_df),
                "rc": rc,
                "rt": rt,
                "error": None,
            }
            
        except Exception as parse_error:
            error_msg = f"解析交易明细数据失败: {str(parse_error)}"
            logger.error(
                f"获取每秒成交数据失败: sec_id={sec_id}, date={trade_date_str}, {error_msg}",
                exc_info=True
            )
            return {
                "success": False,
                "code": stock_code,
                "market": market,
                "decimal": decimal_places,
                "pre_price": pre_price,
                "data": pd.DataFrame(),
                "total_records": 0,
                "rc": rc,
                "rt": rt,
                "error": error_msg,
            }
        
    except Exception as e:
        error_msg = f"请求失败: {str(e)}"
        logger.error(
            f"获取每秒成交数据失败: sec_id={sec_id}, date={trade_date_str}, {error_msg}",
            exc_info=True
        )
        return {
            "success": False,
            "code": "",
            "market": 0,
            "decimal": 2,
            "pre_price": 0.0,
            "data": pd.DataFrame(),
            "total_records": 0,
            "rc": -1,
            "rt": 0,
            "error": error_msg,
        }


def fetch_per_second_trade_dataframe(
    client: HttpClient,
    sec_id: str,
    trade_date: Optional[date] = None,
    use_proxy: Optional[bool] = None,
) -> pd.DataFrame:
    """获取东方财富-沪深京 A 股-每秒成交数据（向后兼容版本）.
    
    此函数是 fetch_per_second_trade 的简化版本，直接返回 DataFrame，
    以保持与旧代码的兼容性。
    
    Args:
        client: HttpClient 实例
        sec_id: 股票代码，格式为 "市场代码.股票代码"
        trade_date: 交易日期，如果为None则使用当前日期
        use_proxy: 是否使用代理，如果为None则从配置读取
    
    Returns:
        pd.DataFrame: 包含以下列的 DataFrame:
            - datetime: datetime - 成交时间（包含日期和时间）
            - price: float - 成交价格
            - volume: int - 成交数量（手）
            - field3: int - 字段3（可能为累计成交量或状态）
            - trade_type: int - 交易类型（1=卖出, 2=买入, 4=集合竞价）
        
        如果数据为空或请求失败，返回空的 DataFrame
    """
    result = fetch_per_second_trade(client, sec_id, trade_date, use_proxy)
    if result.get("success") and not result.get("data").empty:
        return result["data"]
        return pd.DataFrame()


__all__ = [
    "fetch_per_second_trade",
    "fetch_per_second_trade_dataframe",
]

