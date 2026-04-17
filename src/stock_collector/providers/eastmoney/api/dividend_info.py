"""东方财富-分红信息接口封装.

用于采集股票分红数据，支持前复权计算
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional, Dict, Any, List

import pandas as pd

# 使用相对导入（包内模块标准做法）
from ....config import load_config
from ....core.http_client import HttpClient
from ....utils.Logger import get_logger
from ..utils import convert_stock_code_to_market_code

logger = get_logger(__name__)

# 东方财富分红信息接口URL
_EM_DIVIDEND_HSF10_URL = "https://emweb.securities.eastmoney.com/PC_HSF10/BonusFinancing/BonusFinancingAjax"
_EM_DATACENTER_URL = "https://datacenter.eastmoney.com/securities/api/data/v1/get"


def get_dividend_info_hsf10(
    symbol: str,
    client: Optional[HttpClient] = None,
    use_proxy: Optional[bool] = None,
) -> pd.DataFrame:
    """
    从HSF10 Ajax接口获取分红信息（首选方案）
    
    接口: https://emweb.securities.eastmoney.com/PC_HSF10/BonusFinancing/BonusFinancingAjax
    
    Args:
        symbol: 股票代码，例如 "600519" 或 "002905"
        client: HttpClient 实例，如果为 None 则创建新实例
        use_proxy: 是否使用代理，如果为 None 则根据 HttpClient 配置决定
    
    Returns:
        分红信息 DataFrame，包含以下列:
        - 公告日期
        - 分红年度
        - 股权登记日
        - 除权除息日
        - 派息日
        - 每10股派息(元)
        - 每10股送股(股)
        - 每10股转增(股)
        - 方案进度
        - 备注
        
        如果请求失败或数据为空，返回空的 DataFrame
    """
    # 转换股票代码为市场代码格式（例如 "SZ002905" 或 "SH600519"）
    market_code = convert_stock_code_to_market_code(symbol)
    
    # 判断市场（SZ或SH）
    if market_code.startswith("0."):
        market = "SZ"
        code_with_market = f"SZ{symbol}"
    elif market_code.startswith("1."):
        market = "SH"
        code_with_market = f"SH{symbol}"
    else:
        # 如果已经是SZ/SH格式，直接使用
        if symbol.startswith("SZ") or symbol.startswith("SH"):
            code_with_market = symbol
            market = symbol[:2]
        else:
            # 默认尝试SZ
            code_with_market = f"SZ{symbol}"
            market = "SZ"
    
    # 构建请求参数
    params = {
        "code": code_with_market,
    }
    
    # 构建请求头（模拟浏览器）
    headers = {
        "Referer": "https://emweb.securities.eastmoney.com/",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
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
        logger.debug(f"请求分红信息（HSF10）: symbol={symbol}, code={code_with_market}")
        
        if use_proxy is None:
            use_proxy = bool(client.proxies_list)
        
        response = client.get(
            _EM_DIVIDEND_HSF10_URL,
            params=params,
            headers=headers,
            use_proxy=use_proxy,
        )
        
        # 解析响应
        data_json = response.json()
        
        # 检查响应结构
        if not data_json or "data" not in data_json:
            logger.warning(f"HSF10接口返回数据格式异常: symbol={symbol}, response_keys={list(data_json.keys()) if data_json else 'None'}")
            return pd.DataFrame()
        
        data = data_json.get("data", {})
        
        # 解析分红数据（根据实际API响应结构调整）
        # 通常返回格式可能是列表或字典
        if isinstance(data, list):
            if len(data) == 0:
                logger.debug(f"HSF10接口返回空数据: symbol={symbol}")
                return pd.DataFrame()
            # 如果是列表，转换为DataFrame
            df = pd.DataFrame(data)
        elif isinstance(data, dict):
            # 如果是字典，尝试提取数据列表
            if "list" in data:
                df = pd.DataFrame(data["list"])
            elif "items" in data:
                df = pd.DataFrame(data["items"])
            else:
                logger.warning(f"HSF10接口返回数据格式未知: symbol={symbol}, data_keys={list(data.keys())}")
                return pd.DataFrame()
        else:
            logger.warning(f"HSF10接口返回数据类型异常: symbol={symbol}, type={type(data)}")
            return pd.DataFrame()
        
        if df.empty:
            logger.debug(f"HSF10接口返回空DataFrame: symbol={symbol}")
            return pd.DataFrame()
        
        logger.info(f"成功获取分红信息（HSF10）: symbol={symbol}, 记录数={len(df)}")
        return df
        
    except Exception as e:
        logger.warning(f"HSF10接口获取分红信息失败: symbol={symbol}, error={str(e)}")
        return pd.DataFrame()
        
    finally:
        # 如果创建了新的 HttpClient，则关闭它
        if should_close:
            client.close()


def get_dividend_info_datacenter(
    symbol: str,
    client: Optional[HttpClient] = None,
    use_proxy: Optional[bool] = None,
) -> pd.DataFrame:
    """
    从datacenter统一接口获取分红信息（主接口）
    
    接口: https://datacenter.eastmoney.com/securities/api/data/v1/get
    
    Args:
        symbol: 股票代码，例如 "600519" 或 "002905"
        client: HttpClient 实例，如果为 None 则创建新实例
        use_proxy: 是否使用代理，如果为 None 则根据 HttpClient 配置决定
    
    Returns:
        分红信息 DataFrame，包含所有页的数据
    """
    # 转换股票代码为市场代码格式（例如 "002905.SZ" 或 "600519.SH"）
    market_code = convert_stock_code_to_market_code(symbol)
    
    # 判断市场并构造SECUCODE格式
    if market_code.startswith("0."):
        secucode = f"{symbol}.SZ"
    elif market_code.startswith("1."):
        secucode = f"{symbol}.SH"
    else:
        # 如果已经是.SZ/.SH格式，直接使用
        if ".SZ" in symbol or ".SH" in symbol:
            secucode = symbol
        else:
            # 默认尝试SZ
            secucode = f"{symbol}.SZ"
    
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
        # 构建请求头
        headers = {
            "Referer": "https://data.eastmoney.com/",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        }
        
        if use_proxy is None:
            use_proxy = bool(client.proxies_list)
        
        # 首先获取第一页，了解总页数
        all_data = []
        page_number = 1
        page_size = 50  # 每页50条
        total_pages = None
        
        logger.debug(f"请求分红信息（datacenter）: symbol={symbol}, secucode={secucode}")
        
        while True:
            # 构建请求参数
            params = {
                "reportName": "RPT_F10_DIVIDEND_MAIN",
                "columns": "ALL",
                "quoteColumns": "",
                "filter": f'(SECUCODE="{secucode}")',
                "pageNumber": str(page_number),
                "pageSize": str(page_size),
                "sortTypes": "-1",  # 降序（最新的在前）
                "sortColumns": "NOTICE_DATE",
                "source": "HSF10",
                "client": "PC",
                "v": str(int(datetime.now().timestamp() * 1000)),  # 时间戳
            }
            
            response = client.get(
                _EM_DATACENTER_URL,
                params=params,
                headers=headers,
                use_proxy=use_proxy,
            )
            
            # 解析响应
            data_json = response.json()
            
            if not data_json or "result" not in data_json:
                logger.warning(f"datacenter接口返回数据格式异常: symbol={symbol}, page={page_number}")
                break
            
            result = data_json.get("result", {})
            data_list = result.get("data", [])
            
            if not data_list:
                logger.debug(f"datacenter接口返回空数据: symbol={symbol}, page={page_number}")
                break
            
            # 记录总页数和总数
            if total_pages is None:
                total_pages = result.get("pages", 1)
                total_count = result.get("count", 0)
                logger.info(f"分红信息总页数: {total_pages}, 总记录数: {total_count}")
            
            all_data.extend(data_list)
            
            # 如果已经是最后一页，退出循环
            if page_number >= total_pages:
                break
            
            page_number += 1
        
        if not all_data:
            logger.debug(f"datacenter接口未获取到数据: symbol={symbol}")
            return pd.DataFrame()
        
        df = pd.DataFrame(all_data)
        logger.info(f"成功获取分红信息（datacenter）: symbol={symbol}, 记录数={len(df)}")
        return df
        
    except Exception as e:
        logger.warning(f"datacenter接口获取分红信息失败: symbol={symbol}, error={str(e)}")
        return pd.DataFrame()
        
    finally:
        # 如果创建了新的 HttpClient，则关闭它
        if should_close:
            client.close()


def get_dividend_info(
    symbol: str,
    client: Optional[HttpClient] = None,
    use_proxy: Optional[bool] = None,
    prefer_hsf10: bool = False,  # 默认使用datacenter接口（更稳定、数据更全）
) -> pd.DataFrame:
    """
    获取股票分红信息（自动选择最佳接口）
    
    默认优先使用datacenter接口（推荐），如果prefer_hsf10=True则优先使用HSF10接口
    
    Args:
        symbol: 股票代码，例如 "600519" 或 "002905"
        client: HttpClient 实例，如果为 None 则创建新实例
        use_proxy: 是否使用代理，如果为 None 则根据 HttpClient 配置决定
        prefer_hsf10: 是否优先使用HSF10接口，默认False（推荐使用datacenter）
    
    Returns:
        分红信息 DataFrame
    """
    df = pd.DataFrame()
    
    # 默认优先使用datacenter接口（更稳定、数据更全、支持分页）
    if not prefer_hsf10:
        df = get_dividend_info_datacenter(symbol, client, use_proxy)
        
        if not df.empty:
            logger.info(f"使用datacenter接口获取分红信息成功: symbol={symbol}")
            return df
        
        # 如果datacenter失败，尝试HSF10接口
        logger.info(f"datacenter接口失败，尝试使用HSF10接口获取分红信息: symbol={symbol}")
        df = get_dividend_info_hsf10(symbol, client, use_proxy)
        
        if not df.empty:
            logger.info(f"使用HSF10接口获取分红信息成功: symbol={symbol}")
            return df
    else:
        # 如果指定优先使用HSF10接口
        df = get_dividend_info_hsf10(symbol, client, use_proxy)
        
        if not df.empty:
            logger.info(f"使用HSF10接口获取分红信息成功: symbol={symbol}")
            return df
        
        # 如果HSF10失败，回退到datacenter接口
        logger.info(f"HSF10接口失败，尝试使用datacenter接口获取分红信息: symbol={symbol}")
        df = get_dividend_info_datacenter(symbol, client, use_proxy)
        
        if not df.empty:
            logger.info(f"使用datacenter接口获取分红信息成功: symbol={symbol}")
            return df
    
    logger.warning(f"所有接口都无法获取分红信息: symbol={symbol}")
    return pd.DataFrame()


def _normalize_dividend_dataframe(df: pd.DataFrame, source: str) -> pd.DataFrame:
    """
    标准化分红信息DataFrame的列名
    
    Args:
        df: 原始DataFrame
        source: 数据来源（"hsf10" 或 "datacenter"）
    
    Returns:
        标准化后的DataFrame
    """
    if df.empty:
        return df
    
    # 创建标准化的列名映射（根据实际API返回的列名调整）
    # 不同接口返回的列名可能不同，需要统一映射
    normalized_df = df.copy()
    
    # 这里需要根据实际API返回的列名进行映射
    # 由于API返回格式可能变化，建议先运行查看实际返回的列名
    # 然后根据实际情况调整映射关系
    
    return normalized_df


if __name__ == "__main__":
    # 测试代码
    from stock_collector.core.http_client import HttpClient
    
    client = HttpClient()
    
    try:
        # 测试获取分红信息
        symbol = "002905"
        df = get_dividend_info(symbol, client=client)
        
        print(f"\n获取到 {len(df)} 条分红记录")
        if not df.empty:
            print("\n数据列名:")
            print(list(df.columns))
            print("\n前5条记录:")
            print(df.head())
    finally:
        client.close()

