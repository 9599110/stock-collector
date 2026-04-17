"""东方财富-沪深京 A 股行情总览（优化版）

本模块基于 today_market_overview.py 优化，提供增强的功能：
1. 批量类型转换，减少代码重复
2. 完善的错误处理和重试机制
3. 提取常量配置
4. 增强的数据验证
5. 优化数据获取性能

移植自:
    /Users/cy/myProject/python/stock-spider/collect/eastmoney/today_market_overview_optimized.py

适配到当前项目：
- 使用 HttpClient 而不是 requests
- 使用 get_logger 而不是 dlog
- 保持字段映射到数据库字段（英文）而不是中文列名
- 与现有的 market_overview_collector.py 兼容
"""

from __future__ import annotations

import random
import time
from datetime import datetime
from typing import Any, Dict, List, Optional

import pandas as pd

# 使用相对导入（包内模块标准做法）
from ...config import load_config
from ...core.http_client import HttpClient
from ...core.table_meta import TABLE_TODAY_MARKET_OVERVIEW
from ...utils.Logger import get_logger
from ...utils.interval import sleep_interval

logger = get_logger(__name__)

# ==================== 常量配置 ====================

# API 配置
EASTMONEY_API_BASE = "push2.eastmoney.com"
EASTMONEY_API_PATH = "/api/qt/clist/get"
EASTMONEY_SUBDOMAIN_MIN = 30
EASTMONEY_SUBDOMAIN_MAX = 99

# 请求配置
DEFAULT_PAGE_SIZE = 50000
DEFAULT_PAGE_SIZE_SMALL = 20
REQUEST_TIMEOUT = 30
MAX_RETRIES = 3
RETRY_DELAY = 2
RETRY_BACKOFF = 2
PAGE_FETCH_DELAY = 3

# API 字段配置（与原版保持一致）
DEFAULT_FIELDS = "f2,f3,f4,f5,f6,f7,f8,f9,f10,f11,f12,f14,f15,f16,f17,f18,f20,f21,f22,f23,f24,f25,f26,f37,f38,f39,f40,f41,f45,f46,f48,f49,f57,f61,f100,f112,f113,f114,f115,f221"
DEFAULT_FILTER = "m:0 t:6,m:0 t:80,m:1 t:2,m:1 t:23,m:0 t:81 s:2048"
DEFAULT_UT = "fa5fd1943c7b386f172d6893dbfba10b"

# 从表定义中构建字段映射字典（f字段 -> 数据库字段）
# 根据 columns 定义中的 api_field 属性构建映射
FIELD_NAME_MAPPING: Dict[str, str] = {}
columns = TABLE_TODAY_MARKET_OVERVIEW.get("columns", {})
for db_field, field_meta in columns.items():
    api_field = field_meta.get("api_field")
    if api_field:
        FIELD_NAME_MAPPING[api_field] = db_field

if not FIELD_NAME_MAPPING:
    logger.warning("未找到任何 api_field 映射，请检查 TABLE_TODAY_MARKET_OVERVIEW 定义")
else:
    logger.debug(f"构建字段映射: {len(FIELD_NAME_MAPPING)} 个字段")

# 字段类型定义（用于数据清洗）
# 涨跌幅字段（需要范围检查）
CHANGE_RATE_FIELDS = [
    "change_rate", "speed_increase_60", "speed_increase_all", 
    "roe_weight", "toi_yoy_ratio", "netprofit_yoy_ratio"
]

# 浮点数字段
FLOAT_FIELDS = [
    "new_price", "ups_downs", "amplitude", "turnoverrate", "dtsyl", "volume_ratio",
    "speed_increase_5", "open_price", "high_price", "low_price", "pre_close_price",
    "speed_increase", "pbnewmrq", "basic_eps", "bvps", "per_capital_reserve",
    "per_unassign_profit", "sale_gpr", "debt_asset_ratio", "pe", "pe9"
]

# 大整数字段
BIGINT_FIELDS = [
    "volume", "deal_amount", "total_operate_income", "parent_netprofit",
    "total_shares", "free_shares", "total_market_cap", "free_cap"
]

# 无效值标记
INVALID_VALUE_MARKERS = ["-", "--", "N/A", "n/a", "NA", "na", "NULL", "null", ""]

# 涨跌幅字段范围限制
CHANGE_RATE_MIN = -999999
CHANGE_RATE_MAX = 999999

# ==================== 辅助函数 ====================

def build_url() -> str:
    """构建随机子域名的 API URL"""
    subdomain = random.randint(EASTMONEY_SUBDOMAIN_MIN, EASTMONEY_SUBDOMAIN_MAX)
    return f"https://{subdomain}.{EASTMONEY_API_BASE}{EASTMONEY_API_PATH}"


def validate_response(data_json: Dict[str, Any]) -> bool:
    """验证 API 响应数据
    
    Args:
        data_json: API 响应 JSON 数据
        
    Returns:
        True 如果验证通过
        
    Raises:
        ValueError: 如果响应数据格式错误
    """
    if not isinstance(data_json, dict):
        raise ValueError("响应数据格式错误：不是字典类型")
    
    if "data" not in data_json:
        raise ValueError("响应数据缺少 'data' 字段")
    
    if not isinstance(data_json["data"], dict):
        raise ValueError("响应数据的 'data' 字段不是字典类型")
    
    if "diff" not in data_json["data"]:
        raise ValueError("响应数据缺少 'diff' 字段")
    
    return True


def convert_data_types(df: pd.DataFrame) -> pd.DataFrame:
    """批量转换数据类型（使用数据库字段名）
    
    Args:
        df: 原始 DataFrame（已经映射为数据库字段名）
        
    Returns:
        转换类型后的 DataFrame
    """
    # 替换无效值标记为 None
    df = df.replace(INVALID_VALUE_MARKERS, None)
    
    # 转换浮点数字段
    float_cols = [col for col in FLOAT_FIELDS if col in df.columns]
    if float_cols:
        df[float_cols] = df[float_cols].apply(pd.to_numeric, errors="coerce")
    
    # 转换大整数字段
    bigint_cols = [col for col in BIGINT_FIELDS if col in df.columns]
    if bigint_cols:
        # 先转换为 float，再转换为 Int64（支持 NaN）
        # 逐列处理，避免类型转换错误
        for col in bigint_cols:
            try:
                # 先转换为 numeric（float64），将无效值转换为 NaN
                numeric_series = pd.to_numeric(df[col], errors="coerce")
                # 确保是 float64 类型
                if numeric_series.dtype != "float64":
                    numeric_series = numeric_series.astype("float64")
                # 然后转换为 Int64（可空整数类型）
                df[col] = numeric_series.astype("Int64")
            except (TypeError, ValueError) as e:
                logger.warning(f"转换字段 {col} 到 Int64 时出错: {e}，保持原始类型")
                # 转换失败时，至少尝试转换为 numeric
                df[col] = pd.to_numeric(df[col], errors="coerce")
    
    # 涨跌幅字段范围检查
    change_rate_cols = [col for col in CHANGE_RATE_FIELDS if col in df.columns]
    if change_rate_cols:
        # 批量检查所有涨跌幅字段
        mask_out_of_range = (
            (df[change_rate_cols] < CHANGE_RATE_MIN) | 
            (df[change_rate_cols] > CHANGE_RATE_MAX)
        ).any(axis=1)
        
        if mask_out_of_range.any():
            # 找出超出范围的字段和数量
            for col in change_rate_cols:
                col_mask = (df[col] < CHANGE_RATE_MIN) | (df[col] > CHANGE_RATE_MAX)
                if col_mask.any():
                    count = col_mask.sum()
                    logger.warning(f"字段 {col} 有 {count} 条数据超出范围，设置为 NULL")
                    df.loc[col_mask, col] = None
    
    # 处理日期字段：listing_date (上市时间) 和 report_date (报告期)
    date_fields = ["listing_date", "report_date"]
    for date_field in date_fields:
        if date_field in df.columns:
            df[date_field] = df[date_field].apply(_parse_date_field)
    
    # 将 NaN、NaT、pd.NA 替换为 None（Python 的 None）
    df = df.replace({pd.NA: None, pd.NaT: None})
    df = df.where(pd.notnull(df), None)
    
    return df


def _parse_date_field(val: Any) -> Optional[Any]:
    """
    解析日期字段（支持多种格式）
    
    支持格式：
    - 时间戳（毫秒）：int/float
    - YYYYMMDD 字符串：8位字符串
    - 其他格式：尝试 pandas 解析
    
    Args:
        val: 日期值
        
    Returns:
        解析后的 date 对象或 None
    """
    if pd.isna(val) or val is None:
        return None
    try:
        # 如果是时间戳（毫秒）
        if isinstance(val, (int, float)):
            from datetime import date
            return datetime.fromtimestamp(val / 1000).date()
        # 如果是字符串 YYYYMMDD 格式
        elif isinstance(val, str) and len(val) == 8 and val.isdigit():
            return datetime.strptime(val, "%Y%m%d").date()
        # 尝试 pandas 解析
        else:
            dt = pd.to_datetime(val, errors="coerce")
            return dt.date() if pd.notna(dt) else None
    except (ValueError, TypeError, OSError) as e:
        logger.debug(f"日期解析失败: {val}, 错误: {e}")
        return None


def retry_on_failure(
    max_retries: int = MAX_RETRIES, 
    delay: int = RETRY_DELAY, 
    backoff: int = RETRY_BACKOFF
):
    """重试装饰器（指数退避）
    
    注意：HttpClient 内部已有重试机制，此装饰器用于额外的业务逻辑重试
    
    Args:
        max_retries: 最大重试次数
        delay: 初始延迟（秒）
        backoff: 退避倍数
    """
    def decorator(func):
        def wrapper(*args, **kwargs):
            last_exception = None
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except (ValueError, KeyError) as e:
                    # 数据格式错误，不重试
                    logger.error(f"{func.__name__} 数据格式错误: {e}")
                    raise
                except Exception as e:
                    last_exception = e
                    if attempt == max_retries - 1:
                        break
                    wait_time = delay * (backoff ** attempt)
                    logger.warning(
                        f"{func.__name__} 第 {attempt + 1}/{max_retries} 次尝试失败，"
                        f"{wait_time}秒后重试: {e}"
                    )
                    sleep_interval(float(wait_time), variance=0.0)
            
            # 所有重试都失败
            logger.error(f"{func.__name__} 重试 {max_retries} 次后仍然失败")
            raise last_exception
        return wrapper
    return decorator


# ==================== 核心函数 ====================

def today_market_overview_optimized(
    client: Optional[HttpClient] = None,
    page_num: int = 1,
    page_size: int = DEFAULT_PAGE_SIZE,
    order: str = "1",
    sort_field: str = "f22",
    use_proxy: Optional[bool] = None,
    enable_data_validation: bool = True,
    enable_type_conversion: bool = True,
) -> Dict[str, Any]:
    """
    东方财富网-沪深京 A 股-实时行情（单页，优化版）
    
    Args:
        client: HttpClient实例，如果为None则创建一个默认实例
        page_num: 页码，从1开始
        page_size: 每页大小
        order: 排序方向（"0"=正序，"1"=倒序）
        sort_field: 排序字段，例如 f22（涨速）、f3（涨跌幅）等
        use_proxy: 是否使用代理，如果为None则从配置读取
        enable_data_validation: 是否启用数据验证
        enable_type_conversion: 是否启用类型转换
        
    Returns:
        包含以下字段的字典:
        - data: pd.DataFrame - 当前页的数据（已映射为数据库字段名）
        - page_num: int - 当前页码
        - page_size: int - 每页大小
        - total: int - 总记录数
        - has_more: bool - 是否还有更多页
        - rc: int - API 返回码（0 表示成功）
        - rt: int - API 响应时间（毫秒）
    """
    # 从配置读取默认值
    config = load_config()
    if use_proxy is None:
        use_proxy = config.eastmoney.use_proxy
    
    close_client = False
    if client is None:
        client_kwargs = {}
        if use_proxy:
            client_kwargs["load_proxies_from_file"] = True
        client = HttpClient(**client_kwargs)
        close_client = True
    
    try:
        url = build_url()
        params = {
            "pn": page_num,
            "pz": page_size,
            "po": order,
            "np": "1",
            "ut": DEFAULT_UT,
            "fltt": "2",
            "invt": "2",
            "fid": sort_field,
            "fs": DEFAULT_FILTER,
            "fields": DEFAULT_FIELDS,
            "_": round(datetime.now().timestamp() * 1000),
        }
        
        logger.debug(f"请求东方财富API: {url}, 页码: {page_num}, 每页: {page_size}")
        
        try:
            response = client.get(url, params=params, use_proxy=use_proxy)
            response.raise_for_status()  # 检查 HTTP 状态码
            
            data_json = response.json()
        except Exception as e:
            logger.error(f"请求失败: {url}, 错误: {e}")
            raise
        
        # 数据验证
        if enable_data_validation:
            validate_response(data_json)
        
        # 检查数据是否为空
        diff = data_json.get("data", {}).get("diff", [])
        if not diff:
            logger.info(f"页码 {page_num} 无数据")
            return {
                "data": pd.DataFrame(),
                "page_num": page_num,
                "page_size": page_size,
                "total": 0,
                "has_more": False,
                "rc": data_json.get("rc", -1),
                "rt": data_json.get("rt", 0),
            }
        
        # 构建 DataFrame
        temp_df = pd.DataFrame(diff)
        
        # 字段映射：f字段 -> 数据库字段名
        if FIELD_NAME_MAPPING:
            # 只映射存在的字段
            columns_to_rename = {k: v for k, v in FIELD_NAME_MAPPING.items() if k in temp_df.columns}
            temp_df = temp_df.rename(columns=columns_to_rename)
            logger.debug(f"字段映射: {len(columns_to_rename)} 个字段")
        
        # 类型转换
        if enable_type_conversion:
            temp_df = convert_data_types(temp_df)
        
        # 提取元数据
        rc = data_json.get("rc", -1)
        rt = data_json.get("rt", 0)
        total = data_json.get("data", {}).get("total", 0)
        
        # 判断是否还有更多页
        current_end = page_num * page_size
        has_more = len(temp_df) == page_size and (total > current_end if total > 0 else True)
        
        logger.info(
            f"成功获取页码 {page_num} 的数据，共 {len(temp_df)} 条记录，"
            f"总计 {total} 条，响应时间 {rt}ms，rc={rc}"
        )
        
        return {
            "data": temp_df,
            "page_num": page_num,
            "page_size": page_size,
            "total": total,
            "has_more": has_more,
            "rc": rc,
            "rt": rt,
        }
        
    finally:
        if close_client and client:
            client.close()


def today_all_market_overview_optimized(
    client: Optional[HttpClient] = None,
    sort_field: str = "f22",
    order: str = "1",
    max_pages: Optional[int] = None,
    page_size: int = DEFAULT_PAGE_SIZE_SMALL,
    use_proxy: Optional[bool] = None,
    delay_min: Optional[float] = None,
    delay_max: Optional[float] = None,
    enable_data_validation: bool = True,
    enable_type_conversion: bool = True,
) -> pd.DataFrame:
    """
    东方财富网-沪深京 A 股-实时行情（全部数据，自动分页，优化版）
    
    Args:
        client: HttpClient实例，如果为None则创建一个默认实例
        sort_field: 排序字段
        order: 排序方向
        max_pages: 最大页数限制（None 表示不限制）
        page_size: 每页大小
        use_proxy: 是否使用代理，如果为None则从配置读取
        delay_min: 每页请求之间的最小延迟秒数，如果为None则从配置读取
        delay_max: 每页请求之间的最大延迟秒数，如果为None则从配置读取
        enable_data_validation: 是否启用数据验证
        enable_type_conversion: 是否启用类型转换
        
    Returns:
        pd.DataFrame: 所有股票行情数据（已映射为数据库字段名，已去重）
    """
    # 从配置读取默认值
    config = load_config()
    if use_proxy is None:
        use_proxy = config.eastmoney.use_proxy
    delay_min = delay_min if delay_min is not None else config.eastmoney.request_interval_min
    delay_max = delay_max if delay_max is not None else config.eastmoney.request_interval_max
    
    # 确保最小值不大于最大值
    if delay_min > delay_max:
        delay_min, delay_max = delay_max, delay_min
        logger.warning(
            f"请求间隔最小值({delay_min})大于最大值({delay_max})，已自动交换"
        )
    
    close_client = False
    if client is None:
        client_kwargs = {}
        if use_proxy:
            client_kwargs["load_proxies_from_file"] = True
        client = HttpClient(**client_kwargs)
        close_client = True
    
    try:
        all_data = []
        page_num = 1
        
        logger.info(
            f"开始获取全部市场行情数据（优化版），排序字段: {sort_field}, "
            f"use_proxy={use_proxy}, delay={delay_min:.2f}-{delay_max:.2f}s"
        )
        
        while True:
            # 检查最大页数限制
            if max_pages and page_num > max_pages:
                logger.info(f"达到最大页数限制 {max_pages}，停止获取")
                break
            
            try:
                result = today_market_overview_optimized(
                    client=client,
                    page_num=page_num,
                    page_size=page_size,
                    order=order,
                    sort_field=sort_field,
                    use_proxy=use_proxy,
                    enable_data_validation=enable_data_validation,
                    enable_type_conversion=enable_type_conversion,
                )
                
                page_df = result["data"]
                total = result["total"]
                rc = result["rc"]
                
                # 检查 API 返回码
                if rc != 0:
                    logger.warning(
                        f"第 {page_num} 页 API 返回非成功状态码: rc={rc}, "
                        f"继续尝试下一页"
                    )
                
            except Exception as e:
                logger.error(
                    f"获取第 {page_num} 页失败: {e}",
                    exc_info=True
                )
                # 如果已经有数据，返回已获取的数据
                if all_data:
                    logger.warning("部分数据获取失败，返回已获取的数据")
                    break
                else:
                    # 第一页就失败，抛出异常
                    raise
            
            # 如果没有数据，说明已经获取完所有页
            if page_df.empty:
                logger.info(f"页码 {page_num} 无数据，停止获取")
                break
            
            all_data.append(page_df)
            logger.info(
                f"已获取第 {page_num} 页，共 {len(page_df)} 条记录，"
                f"累计 {sum(len(d) for d in all_data)} 条"
            )
            
            # 如果返回的数据少于每页大小，说明已经是最后一页
            if len(page_df) < page_size:
                logger.info(f"返回数据量少于每页大小，已获取完所有数据")
                break
            
            # 检查是否还有更多页
            has_more = result.get("has_more", False)
            if not has_more:
                logger.info(f"第 {page_num} 页后无更多数据，停止获取")
                break
            
            # 如果累计数据量已达到总数，也停止
            if total > 0 and sum(len(d) for d in all_data) >= total:
                logger.info(f"已获取全部数据，停止获取")
                break
            
            page_num += 1
            
            # 延迟，避免请求过快
            if page_num > 1 and delay_min > 0:  # 第一页不需要延迟
                delay = random.uniform(delay_min, delay_max)
                sleep_interval(delay, variance=0.0)
                logger.debug(f"请求间隔: {delay:.2f}秒")
        
        # 合并所有数据
        if all_data:
            result_df = pd.concat(all_data, ignore_index=True)
            # 去重（基于股票代码）
            if "code" in result_df.columns:
                before_dedup = len(result_df)
                result_df = result_df.drop_duplicates(subset="code", keep="first")
                after_dedup = len(result_df)
                if before_dedup != after_dedup:
                    logger.info(f"去重: {before_dedup} -> {after_dedup} 条记录")
            logger.info(f"数据获取完成，共 {len(result_df)} 条唯一记录")
            return result_df
        else:
            logger.warning("未获取到任何数据")
            return pd.DataFrame()
    
    finally:
        if close_client and client:
            client.close()


# ==================== 主函数 ====================

if __name__ == "__main__":
    # 测试单页获取
    print("测试单页数据获取（优化版）...")
    result = today_market_overview_optimized(page_num=1, page_size=20)
    df = result["data"]
    print(f"获取到 {len(df)} 条记录")
    print(f"API返回码: rc={result['rc']}, 响应时间: {result['rt']}ms")
    if not df.empty:
        print(df.head())
    
    print("\n" + "=" * 60 + "\n")
    
    # 测试全部数据获取（限制页数）
    print("测试全部数据获取（限制5页）...")
    all_df = today_all_market_overview_optimized(max_pages=5, page_size=20)
    print(f"获取到 {len(all_df)} 条唯一记录")
    if not all_df.empty:
        print(all_df.head())

