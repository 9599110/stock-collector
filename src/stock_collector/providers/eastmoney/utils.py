"""东方财富Provider工具函数

提供股票代码转换、交易时间检查、客户端创建等工具函数

注意：股票代码转换函数已统一到 stock_collector.utils.stock_code
这里保留别名以保持向后兼容性
"""

from __future__ import annotations

from datetime import datetime, time
from typing import Optional, Tuple

# 从统一工具模块导入，避免重复实现
from stock_collector.utils.stock_code import (
    convert_stock_code_to_market_code as _convert_stock_code_to_market_code,
    get_market_code as _get_market_code,
    get_sec_id as _get_sec_id,
)

# 导入配置和客户端相关模块
from stock_collector.config import load_config
from stock_collector.core.http_client import HttpClient


def convert_stock_code_to_market_code(code: str) -> str:
    """将股票代码转换为市场代码格式（别名，保持向后兼容）
    
    此函数现在使用统一的工具函数实现，保留此接口以保持向后兼容性
    
    Args:
        code: 股票代码，例如 "600410" 或 "300420"
        
    Returns:
        市场代码格式，例如 "1.600410" 或 "0.300420"
    """
    return _convert_stock_code_to_market_code(code)


# 导出统一的工具函数，方便使用
get_market_code = _get_market_code
get_sec_id = _get_sec_id


def is_trading_time(check_date: Optional[datetime] = None) -> bool:
    """判断当前时间是否为交易时间
    
    交易时间：
    - 周一至周五
    - 上午：9:30 - 11:30
    - 下午：13:00 - 15:00
    
    Args:
        check_date: 要检查的日期时间，如果为None则使用当前时间
        
    Returns:
        True 如果在交易时间内，否则 False
    """
    if check_date is None:
        check_date = datetime.now()
    
    # 判断是否为周一至周五（0=周一，6=周日）
    weekday = check_date.weekday()
    if weekday >= 5:  # 周六或周日
        return False
    
    # 判断是否在交易时间
    current_time = check_date.time()
    
    # 上午交易时间：9:30 - 11:30
    trading_start_morning = time(9, 30)
    trading_end_morning = time(11, 30)
    
    # 下午交易时间：13:00 - 15:00
    trading_start_afternoon = time(13, 0)
    trading_end_afternoon = time(15, 0)
    
    if (trading_start_morning <= current_time <= trading_end_morning) or \
       (trading_start_afternoon <= current_time <= trading_end_afternoon):
        return True
    
    return False


def format_number_with_separator(number: float | int | None) -> str:
    """格式化数字，添加千位分隔符
    
    Args:
        number: 要格式化的数字，如果为None则返回"0"
        
    Returns:
        格式化后的字符串，例如 "1,234,567"
    """
    if number is None:
        return "0"
    try:
        return f"{float(number):,}"
    except (ValueError, TypeError):
        return "0"


def get_use_proxy_from_config(use_proxy: Optional[bool] = None) -> bool:
    """从配置获取是否使用代理
    
    Args:
        use_proxy: 是否使用代理，如果为None则从配置读取
        
    Returns:
        是否使用代理
    """
    if use_proxy is not None:
        return use_proxy
    config = load_config()
    return config.eastmoney.use_proxy


def create_http_client_if_needed(
    client: Optional[HttpClient],
    use_proxy: Optional[bool] = None,
) -> Tuple[HttpClient, bool]:
    """创建HttpClient实例（如果需要）.
    
    这是一个统一的工具函数，用于在多个API模块中创建HttpClient实例，
    避免重复代码。
    
    Args:
        client: 可选的HttpClient实例
        use_proxy: 是否使用代理，如果为None则从配置读取
        
    Returns:
        (client_instance, should_close) 元组，should_close表示是否需要在finally中关闭client
    """
    if client is None:
        use_proxy_value = get_use_proxy_from_config(use_proxy)
        config = load_config()
        client_kwargs = {}

        if use_proxy_value:
            # 优先使用配置里的代理池（适合接入“可靠的固定代理/付费代理”）
            # 若未配置代理池，再回退到从当日文件加载（适合跑代理采集脚本生成池）
            if config.proxies.pool:
                client_kwargs["proxies"] = config.proxies.pool
            else:
                client_kwargs["load_proxies_from_file"] = True

        return HttpClient(**client_kwargs), True
    return client, False

