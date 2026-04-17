"""股票代码工具函数 - 统一实现

提供股票代码相关的工具函数，避免在多个地方重复实现
"""

from __future__ import annotations

from typing import Union


def get_market_code(stock_code: str) -> int:
    """根据股票代码判断市场代码
    
    Args:
        stock_code: 股票代码（6位数字），例如 "600519" 或 "300345"
        
    Returns:
        市场代码：1=上交所, 0=深交所
        
    Examples:
        >>> get_market_code("600519")
        1
        >>> get_market_code("300345")
        0
        >>> get_market_code("002905")
        0
    """
    code = str(stock_code).strip()
    
    # 如果已经是市场代码格式（包含点），提取股票代码部分
    if "." in code:
        code = code.split(".")[-1]
    
    if code.startswith("6"):
        return 1  # 上交所
    else:
        return 0  # 深交所（包括主板、中小板、创业板）


def get_sec_id(stock_code: str) -> str:
    """将股票代码转换为sec_id格式（东方财富API格式）
    
    Args:
        stock_code: 股票代码（6位数字），例如 "600519" 或 "300345"
        
    Returns:
        sec_id格式，例如 "1.600519" 或 "0.300345"
        
    Examples:
        >>> get_sec_id("600519")
        '1.600519'
        >>> get_sec_id("300345")
        '0.300345'
    """
    market = get_market_code(stock_code)
    
    # 如果已经是sec_id格式，直接返回
    if "." in stock_code:
        return stock_code
    
    return f"{market}.{stock_code}"


def convert_stock_code_to_market_code(code: str) -> str:
    """将股票代码转换为市场代码格式（别名，保持向后兼容）
    
    这是 get_sec_id() 的别名，用于保持向后兼容性
    
    Args:
        code: 股票代码（6位数字）
        
    Returns:
        市场代码格式，例如 "1.600519" 或 "0.300345"
    """
    return get_sec_id(code)


def is_valid_stock_code(code: Union[str, int]) -> bool:
    """验证股票代码是否有效
    
    Args:
        code: 股票代码（字符串或整数）
        
    Returns:
        True 如果代码有效，否则 False
        
    Examples:
        >>> is_valid_stock_code("600519")
        True
        >>> is_valid_stock_code("12345")
        False
        >>> is_valid_stock_code("1.600519")
        True
    """
    code_str = str(code).strip()
    
    # 如果是sec_id格式，提取股票代码部分
    if "." in code_str:
        code_str = code_str.split(".")[-1]
    
    # 检查是否为6位数字
    if not code_str.isdigit():
        return False
    
    if len(code_str) != 6:
        return False
    
    # 检查市场代码（第一位必须是0、1、2、3、6、8、9）
    first_digit = code_str[0]
    valid_first_digits = ['0', '1', '2', '3', '6', '8', '9']
    
    return first_digit in valid_first_digits


def normalize_stock_code(code: Union[str, int]) -> str:
    """标准化股票代码格式
    
    将各种格式的股票代码转换为标准6位数字格式
    
    Args:
        code: 股票代码（可能是sec_id格式或其他格式）
        
    Returns:
        标准化的6位数字股票代码
        
    Examples:
        >>> normalize_stock_code("1.600519")
        '600519'
        >>> normalize_stock_code("600519")
        '600519'
        >>> normalize_stock_code(600519)
        '600519'
    """
    code_str = str(code).strip()
    
    # 如果是sec_id格式，提取股票代码部分
    if "." in code_str:
        code_str = code_str.split(".")[-1]
    
    # 确保是6位数字
    if code_str.isdigit() and len(code_str) == 6:
        return code_str
    
    raise ValueError(f"Invalid stock code format: {code}")


def normalize_exchange(exchange: Union[str, None]) -> str:
    """
    标准化交易所字段格式，将各种格式的交易所标识转换为标准格式 "SH" 或 "SZ".
    
    支持多种输入格式：
    - "SH" / "SZ" (标准格式)
    - "上海" / "深圳" (中文名称)
    - "shanghai" / "shenzhen" (英文名称，不区分大小写)
    - "1" / "0" (市场代码：1=上交所, 0=深交所)
    - "SSE" / "SZSE" (交易所代码)
    
    注意：此函数不接受 None 或空字符串，如果需要根据股票代码推断，请使用 normalize_exchange_by_code 函数。
    
    Args:
        exchange: 交易所标识（可以是多种格式），不能为 None 或空字符串
        
    Returns:
        标准化的交易所代码："SH" 或 "SZ"
        
    Raises:
        ValueError: 如果 exchange 为 None、空字符串或无法识别的格式
        
    Examples:
        >>> normalize_exchange("SH")
        'SH'
        >>> normalize_exchange("深圳")
        'SZ'
        >>> normalize_exchange("1")
        'SH'
        >>> normalize_exchange("0")
        'SZ'
        >>> normalize_exchange("SSE")
        'SH'
        >>> normalize_exchange("SZSE")
        'SZ'
    """
    if exchange is None or str(exchange).strip() == "":
        raise ValueError("exchange 不能为 None 或空字符串，如果无法确定交易所，请使用 normalize_exchange_by_code 函数并提供股票代码")
    
    exchange_str = str(exchange).strip().upper()
    
    # 标准格式直接返回
    if exchange_str in ("SH", "SZ"):
        return exchange_str
    
    # 市场代码：1=上交所, 0=深交所
    if exchange_str == "1":
        return "SH"
    if exchange_str == "0":
        return "SZ"
    
    # 中文名称
    if exchange_str in ("上海", "上海证券交易所", "上交所"):
        return "SH"
    if exchange_str in ("深圳", "深圳证券交易所", "深交所", "深圳交易所"):
        return "SZ"
    
    # 英文名称（不区分大小写）
    if exchange_str in ("SHANGHAI", "SSE", "SHANGHAI STOCK EXCHANGE"):
        return "SH"
    if exchange_str in ("SHENZHEN", "SZSE", "SHENZHEN STOCK EXCHANGE"):
        return "SZ"
    
    # 如果无法识别，抛出异常
    raise ValueError(f"无法识别的交易所格式: {exchange}")


def normalize_exchange_by_code(exchange: Union[str, None], code: Union[str, None] = None) -> str:
    """
    标准化交易所字段格式，如果 exchange 为 None 或无法识别，则根据股票代码推断.
    
    Args:
        exchange: 交易所标识（可以是多种格式），如果为 None 则根据代码推断
        code: 可选的股票代码，用于推断交易所（如果 exchange 为 None 或无法识别）
        
    Returns:
        标准化的交易所代码："SH" 或 "SZ"
        
    Examples:
        >>> normalize_exchange_by_code("SH")
        'SH'
        >>> normalize_exchange_by_code(None, code="600519")
        'SH'
        >>> normalize_exchange_by_code(None, code="000001")
        'SZ'
        >>> normalize_exchange_by_code("", code="600519")
        'SH'
    """
    # 如果 exchange 有值，尝试标准化
    if exchange is not None and str(exchange).strip() != "":
        try:
            return normalize_exchange(exchange)
        except ValueError:
            # 如果无法识别，尝试根据代码推断
            pass
    
    # 如果 exchange 为空或无法识别，根据股票代码推断
    if code:
        market_code = get_market_code(code)
        return "SH" if market_code == 1 else "SZ"
    
    # 如果既没有 exchange 也没有 code，抛出异常
    raise ValueError("无法确定交易所：exchange 和 code 都为空或无效")


def get_jys_by_code(code: Union[str, None]) -> str:
    """
    根据股票代码获取交易所代码（jys 字段）.
    
    这是 normalize_exchange_by_code(None, code) 的便捷函数。
    
    Args:
        code: 股票代码（6位数字）
        
    Returns:
        交易所代码："SH" 或 "SZ"
        
    Examples:
        >>> get_jys_by_code("600519")
        'SH'
        >>> get_jys_by_code("000001")
        'SZ'
        >>> get_jys_by_code("300345")
        'SZ'
    """
    if not code:
        raise ValueError("股票代码不能为空")
    
    normalized_code = normalize_stock_code(code)
    market_code = get_market_code(normalized_code)
    return "SH" if market_code == 1 else "SZ"

